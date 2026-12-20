"""Client asynchrone HAPI FHIR R4B avec injection anti-boucle et isolation multi-tenant."""

from typing import Any

import httpx
from fhir.resources.R4B.bundle import Bundle
from fhir.resources.R4B.coding import Coding
from fhir.resources.R4B.meta import Meta
from fhir.resources.R4B.resource import Resource

from app.fhir.constants import (
    TENANT_TAG_SYSTEM,
    org_reference,
)
from app.fhir.exceptions import (
    FhirConflictError,
    FhirNotFoundError,
    FhirUpstreamError,
    FhirValidationError,
)

FHIR_JSON_HEADERS = {
    "Content-Type": "application/fhir+json",
    "Accept": "application/fhir+json",
}


def upsert_meta_tag(resource: Resource, system: str, code: str) -> None:
    """Insère ou remplace un tag `meta.tag` identifié par son `system`."""
    existing_meta = resource.meta
    existing_tags: list[Coding] = (
        list(existing_meta.tag) if existing_meta and existing_meta.tag else []
    )
    filtered_tags = [tag for tag in existing_tags if tag.system != system]
    filtered_tags.append(Coding(system=system, code=code))

    if existing_meta is None:
        resource.meta = Meta(tag=filtered_tags)
    else:
        existing_meta.tag = filtered_tags


def remove_meta_tag(resource: Resource, system: str) -> None:
    """Supprime tous les tags `meta.tag` correspondant à `system`."""
    if resource.meta is None or not resource.meta.tag:
        return
    filtered_tags = [tag for tag in resource.meta.tag if tag.system != system]
    resource.meta.tag = filtered_tags or None


def get_meta_tag(resource: Resource, system: str) -> str | None:
    """Retourne le `code` du premier tag `meta.tag` correspondant à `system`."""
    if resource.meta is None or not resource.meta.tag:
        return None
    for tag in resource.meta.tag:
        if tag.system == system and tag.code:
            return str(tag.code)
    return None


def ensure_tenant_tag(resource: Resource, tenant_id: str) -> None:
    """Attache le tag de cloisonnement multi-tenant `urn:hms:tenant` à une ressource."""
    upsert_meta_tag(resource, TENANT_TAG_SYSTEM, org_reference(tenant_id))


def verify_tenant_ownership(resource: Resource, tenant_id: str) -> None:
    """Vérifie qu'une ressource FHIR appartient bien au tenant demandé.

    Lève `FhirNotFoundError` en cas de non-appartenance afin de masquer
    l'existence de ressources d'autres établissements.
    """
    expected_ref = org_reference(tenant_id)
    resource_type = getattr(resource, "__resource_type__", None) or resource.get_resource_type()

    if resource_type == "Organization":
        if resource.id != expected_ref.removeprefix("Organization/"):
            raise FhirNotFoundError("Établissement introuvable")
        return

    if resource_type == "Location":
        managing_org = getattr(resource, "managingOrganization", None)
        ref = getattr(managing_org, "reference", None)
        if ref != expected_ref:
            raise FhirNotFoundError("Ressource Location introuvable pour cet établissement")
        return

    if resource_type == "Device":
        owner = getattr(resource, "owner", None)
        ref = getattr(owner, "reference", None)
        if ref != expected_ref:
            raise FhirNotFoundError("Équipement introuvable pour cet établissement")
        return

    tag_code = get_meta_tag(resource, TENANT_TAG_SYSTEM)
    if tag_code != expected_ref:
        raise FhirNotFoundError(f"Ressource {resource_type} introuvable pour cet établissement")


class FhirClient:
    """Client HTTP asynchrone encapsulant toutes les interactions avec HAPI FHIR."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        base_url: str,
        source_urn: str,
    ) -> None:
        self._http = http_client
        self._base_url = base_url.rstrip("/")
        self._source_urn = source_urn

    def _inject_source(self, resource: Resource) -> None:
        """Injecte `meta.source` sur chaque écriture pour la prévention anti-boucle."""
        if resource.meta is None:
            resource.meta = Meta(source=self._source_urn)
        else:
            resource.meta.source = self._source_urn

    def _url(self, path: str) -> str:
        return f"{self._base_url}/{path.lstrip('/')}"

    def _handle_error_response(self, response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        detail = response.text.strip() or f"Erreur HAPI FHIR (HTTP {response.status_code})"
        if response.status_code in (404, 410):
            raise FhirNotFoundError("Ressource FHIR introuvable")
        if response.status_code in (409, 412):
            raise FhirConflictError(detail)
        if response.status_code in (400, 422):
            raise FhirValidationError(detail)
        raise FhirUpstreamError(f"Erreur serveur HAPI FHIR ({response.status_code})")

    async def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        content: bytes | None = None,
    ) -> httpx.Response:
        try:
            response = await self._http.request(
                method,
                url,
                params=params,
                content=content,
                headers=FHIR_JSON_HEADERS,
            )
        except httpx.HTTPError as exc:
            raise FhirUpstreamError("Serveur HAPI FHIR indisponible") from exc
        self._handle_error_response(response)
        return response

    async def create[T: Resource](self, resource: T) -> T:
        """Crée une ressource sur HAPI FHIR (`POST /{ResourceType}`)."""
        self._inject_source(resource)
        resource_type = resource.get_resource_type()
        payload = resource.model_dump_json(exclude_none=True).encode("utf-8")
        response = await self._request("POST", self._url(resource_type), content=payload)
        return type(resource).model_validate_json(response.content)

    async def read[T: Resource](
        self,
        model_cls: type[T],
        resource_type: str,
        fhir_id: str,
        *,
        tenant_id: str | None = None,
    ) -> T:
        """Lit une ressource par identifiant et vérifie optionnellement son tenant."""
        response = await self._request("GET", self._url(f"{resource_type}/{fhir_id}"))
        resource = model_cls.model_validate_json(response.content)
        if tenant_id is not None:
            verify_tenant_ownership(resource, tenant_id)
        return resource

    async def update[T: Resource](
        self,
        resource: T,
        *,
        tenant_id: str | None = None,
    ) -> T:
        """Met à jour une ressource sur HAPI FHIR (`PUT /{ResourceType}/{id}`)."""
        if not resource.id:
            raise FhirValidationError("Identifiant FHIR requis pour la mise à jour")
        if tenant_id is not None:
            verify_tenant_ownership(resource, tenant_id)
        self._inject_source(resource)
        resource_type = resource.get_resource_type()
        payload = resource.model_dump_json(exclude_none=True).encode("utf-8")
        response = await self._request(
            "PUT",
            self._url(f"{resource_type}/{resource.id}"),
            content=payload,
        )
        return type(resource).model_validate_json(response.content)

    async def delete[T: Resource](
        self,
        model_cls: type[T],
        resource_type: str,
        fhir_id: str,
        *,
        tenant_id: str | None = None,
    ) -> None:
        """Supprime une ressource après vérification de son appartenance au tenant."""
        if tenant_id is not None:
            await self.read(model_cls, resource_type, fhir_id, tenant_id=tenant_id)
        await self._request("DELETE", self._url(f"{resource_type}/{fhir_id}"))

    async def search[T: Resource](
        self,
        model_cls: type[T],
        resource_type: str,
        params: dict[str, str] | None = None,
        *,
        tenant_id: str | None = None,
        max_pages: int = 20,
    ) -> list[T]:
        """Recherche des ressources et déroule automatiquement la pagination FHIR `Bundle`."""
        results: list[T] = []
        next_url: str | None = self._url(resource_type)
        next_params: dict[str, str] | None = dict(params) if params else None
        pages = 0

        while next_url is not None and pages < max_pages:
            pages += 1
            response = await self._request("GET", next_url, params=next_params)
            next_params = None

            bundle = Bundle.model_validate_json(response.content)
            for entry in bundle.entry or []:
                raw_res: Any = entry.resource
                if raw_res is None:
                    continue
                if isinstance(raw_res, model_cls):
                    parsed = raw_res
                elif isinstance(raw_res, Resource):
                    if raw_res.get_resource_type() != resource_type:
                        continue
                    parsed = model_cls.model_validate(raw_res.model_dump(by_alias=True))
                elif isinstance(raw_res, dict) and raw_res.get("resourceType") == resource_type:
                    parsed = model_cls.model_validate(raw_res)
                else:
                    continue

                if tenant_id is not None:
                    try:
                        verify_tenant_ownership(parsed, tenant_id)
                    except FhirNotFoundError:
                        continue
                results.append(parsed)

            next_url = None
            for link in bundle.link or []:
                if link.relation == "next" and link.url:
                    next_url = str(link.url)
                    break

        return results

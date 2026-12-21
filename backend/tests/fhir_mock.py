"""Serveur HAPI FHIR R4 simulé en mémoire pour les tests unitaires (`respx`)."""

import json
import re
from copy import deepcopy
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import respx


class InMemoryFhirServer:
    """Simule un serveur HAPI FHIR R4 (`POST`, `GET`, `PUT`, `DELETE`, recherche + pagination)."""

    def __init__(self, base_url: str = "http://fhir.test/fhir", *, page_size: int = 50) -> None:
        self.base_url = base_url.rstrip("/")
        self.page_size = page_size
        self.store: dict[str, dict[str, dict[str, Any]]] = {}
        self._counters: dict[str, int] = {}

    def seed(self, resource: dict[str, Any]) -> dict[str, Any]:
        """Insère directement une ressource FHIR brute dans le store en mémoire."""
        resource_type = str(resource["resourceType"])
        bucket = self.store.setdefault(resource_type, {})
        res = deepcopy(resource)
        if not res.get("id"):
            next_idx = self._counters.get(resource_type, 0) + 1
            self._counters[resource_type] = next_idx
            res["id"] = f"{resource_type.lower()}-{next_idx}"
        bucket[str(res["id"])] = res
        return deepcopy(res)

    def get_raw(self, resource_type: str, fhir_id: str) -> dict[str, Any] | None:
        """Retourne la ressource FHIR brute stockée (pour vérifier `meta.source`, tags, etc.)."""
        item = self.store.get(resource_type, {}).get(fhir_id)
        return deepcopy(item) if item is not None else None

    def list_raw(self, resource_type: str) -> list[dict[str, Any]]:
        """Retourne toutes les ressources brutes d'un type donné."""
        return [deepcopy(item) for item in self.store.get(resource_type, {}).values()]

    def _matches_search(self, res: dict[str, Any], params: dict[str, list[str]]) -> bool:
        if "organization" in params:
            expected = params["organization"][0]
            if res.get("resourceType") == "Device":
                actual = (res.get("owner") or {}).get("reference")
            else:
                actual = (res.get("managingOrganization") or {}).get("reference")
            if actual != expected:
                return False

        if "_tag" in params:
            expected_tag = params["_tag"][0]
            tags = (res.get("meta") or {}).get("tag") or []
            if "|" in expected_tag:
                system, code = expected_tag.split("|", 1)
                if not any(t.get("system") == system and t.get("code") == code for t in tags):
                    return False
            elif not any(t.get("code") == expected_tag for t in tags):
                return False

        return True

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Traite une requête HTTP FHIR simulée."""
        parsed = urlparse(str(request.url))
        base_path = urlparse(self.base_url).path.rstrip("/")
        rel_path = parsed.path.removeprefix(base_path).strip("/")
        segments = [seg for seg in rel_path.split("/") if seg]
        params = parse_qs(parsed.query)

        if not segments:
            return httpx.Response(404, json={"detail": "Not found"})

        resource_type = segments[0]

        if len(segments) == 1:
            if request.method == "POST":
                body = json.loads(request.content.decode("utf-8"))
                body["resourceType"] = resource_type
                saved = self.seed(body)
                return httpx.Response(201, json=saved)

            if request.method == "GET":
                if resource_type == "Device" and "owner" in params:
                    return httpx.Response(
                        400,
                        json={
                            "resourceType": "OperationOutcome",
                            "issue": [
                                {
                                    "severity": "error",
                                    "code": "processing",
                                    "diagnostics": (
                                        'HAPI-0524: Unknown search parameter "owner" '
                                        'for resource type "Device".'
                                    ),
                                }
                            ],
                        },
                    )
                all_items = [
                    deepcopy(item)
                    for item in self.store.get(resource_type, {}).values()
                    if self._matches_search(item, params)
                ]
                offset = int(params.get("_offset", ["0"])[0])
                requested_count = int(params.get("_count", [str(self.page_size)])[0])
                limit = min(self.page_size, requested_count)
                page_items = all_items[offset : offset + limit]

                links: list[dict[str, str]] = [
                    {"relation": "self", "url": str(request.url)},
                ]
                if offset + limit < len(all_items):
                    next_offset = offset + limit
                    query_parts = [f"_offset={next_offset}", f"_count={limit}"]
                    for key in ("organization", "_tag"):
                        if key in params:
                            query_parts.append(f"{key}={params[key][0]}")
                    next_url = f"{self.base_url}/{resource_type}?{'&'.join(query_parts)}"
                    links.append({"relation": "next", "url": next_url})

                bundle = {
                    "resourceType": "Bundle",
                    "type": "searchset",
                    "total": len(all_items),
                    "link": links,
                    "entry": [{"resource": item} for item in page_items],
                }
                return httpx.Response(200, json=bundle)

        if len(segments) == 2:
            fhir_id = segments[1]
            bucket = self.store.setdefault(resource_type, {})

            if request.method == "GET":
                existing = bucket.get(fhir_id)
                if existing is None:
                    return httpx.Response(404, json={"resourceType": "OperationOutcome"})
                return httpx.Response(200, json=deepcopy(existing))

            if request.method == "PUT":
                body = json.loads(request.content.decode("utf-8"))
                body["resourceType"] = resource_type
                body["id"] = fhir_id
                bucket[fhir_id] = deepcopy(body)
                return httpx.Response(200, json=deepcopy(body))

            if request.method == "DELETE":
                if fhir_id not in bucket:
                    return httpx.Response(404, json={"resourceType": "OperationOutcome"})
                del bucket[fhir_id]
                return httpx.Response(204)

        return httpx.Response(405, json={"detail": "Method not allowed"})

    def mount(self, router: respx.MockRouter) -> None:
        """Enregistre l'intercepteur `respx` sur toutes les routes du serveur FHIR simulé."""
        pattern = re.compile(rf"^{re.escape(self.base_url)}/.*$")
        router.route(url__regex=pattern).mock(side_effect=self.handle_request)

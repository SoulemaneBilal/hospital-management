"""Client FHIR OpenMRS simulé passant exclusivement par le routeur OpenHIM (`:5001`)."""

from typing import Any, Literal

import httpx

BedStatusName = Literal["FREE", "OCCUPIED", "CLEANING", "CLOSED"]

BED_STATUS_TO_HL7: dict[BedStatusName, tuple[str, str]] = {
    "FREE": ("U", "Unoccupied"),
    "OCCUPIED": ("O", "Occupied"),
    "CLEANING": ("H", "Housekeeping"),
    "CLOSED": ("C", "Closed"),
}

HL7_TO_BED_STATUS: dict[str, str] = {
    "U": "FREE",
    "O": "OCCUPIED",
    "H": "CLEANING",
    "C": "CLOSED",
    "K": "RESERVED",
}

FHIR_HEADERS = {
    "Content-Type": "application/fhir+json",
    "Accept": "application/fhir+json",
}


class OpenMrsClient:
    """Simule un SIH tiers interrogeant et mettant à jour FHIR via OpenHIM."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        *,
        router_url: str,
        client_id: str,
        client_password: str,
        source_urn: str = "urn:client:openmrs-simulator",
    ) -> None:
        self._http = http_client
        self._fhir_base = f"{router_url.rstrip('/')}/fhir"
        self._auth = (client_id, client_password)
        self._source_urn = source_urn

    async def list_organizations(self) -> list[dict[str, Any]]:
        """Liste les établissements FHIR en passant par OpenHIM."""
        resp = await self._http.get(
            f"{self._fhir_base}/Organization",
            params={"_count": "50"},
            auth=self._auth,
            headers=FHIR_HEADERS,
        )
        resp.raise_for_status()
        bundle = resp.json()
        orgs: list[dict[str, Any]] = []
        for entry in bundle.get("entry") or []:
            res = entry.get("resource") or {}
            if res.get("resourceType") == "Organization":
                orgs.append({"id": res.get("id", ""), "name": res.get("name", "")})
        return orgs

    async def list_beds(self, organization_id: str) -> list[dict[str, Any]]:
        """Liste les lits (`physicalType=bd`) d'un établissement via OpenHIM."""
        bare_org = organization_id.removeprefix("Organization/")
        resp = await self._http.get(
            f"{self._fhir_base}/Location",
            params={"organization": f"Organization/{bare_org}", "_count": "200"},
            auth=self._auth,
            headers=FHIR_HEADERS,
        )
        resp.raise_for_status()
        bundle = resp.json()
        beds: list[dict[str, Any]] = []
        for entry in bundle.get("entry") or []:
            res = entry.get("resource") or {}
            if res.get("resourceType") != "Location":
                continue
            codings = (res.get("physicalType") or {}).get("coding") or []
            if not any(c.get("code") == "bd" for c in codings):
                continue
            op_code = str((res.get("operationalStatus") or {}).get("code") or "U")
            beds.append(
                {
                    "id": str(res.get("id") or ""),
                    "name": str(res.get("name") or ""),
                    "status_code": op_code,
                    "status": HL7_TO_BED_STATUS.get(op_code, op_code),
                    "ward": str((res.get("partOf") or {}).get("display") or ""),
                }
            )
        return beds

    async def set_bed_status(self, bed_id: str, status: BedStatusName) -> dict[str, Any]:
        """Met à jour le statut d'un lit via `PUT /fhir/Location/{id}` sur OpenHIM.

        Injecte `meta.source = urn:client:openmrs-simulator` afin que le webhook FastAPI
        reconnaisse la source externe et diffuse immédiatement en WebSocket.
        """
        get_resp = await self._http.get(
            f"{self._fhir_base}/Location/{bed_id}",
            auth=self._auth,
            headers=FHIR_HEADERS,
        )
        get_resp.raise_for_status()
        location: dict[str, Any] = get_resp.json()

        hl7_code, hl7_display = BED_STATUS_TO_HL7[status]
        location["operationalStatus"] = {
            "system": "http://terminology.hl7.org/CodeSystem/v2-0116",
            "code": hl7_code,
            "display": hl7_display,
        }

        meta: dict[str, Any] = dict(location.get("meta") or {})
        meta["source"] = self._source_urn
        existing_tags = [
            tag for tag in (meta.get("tag") or []) if tag.get("system") != "urn:hms:bed-status"
        ]
        if existing_tags:
            meta["tag"] = existing_tags
        else:
            meta.pop("tag", None)
        location["meta"] = meta

        put_resp = await self._http.put(
            f"{self._fhir_base}/Location/{bed_id}",
            json=location,
            auth=self._auth,
            headers=FHIR_HEADERS,
        )
        put_resp.raise_for_status()
        result: dict[str, Any] = put_resp.json()
        return result

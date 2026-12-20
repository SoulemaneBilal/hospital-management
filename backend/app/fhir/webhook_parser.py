"""Parseur confiné des payloads webhook HAPI FHIR R4B (avec détection anti-boucle)."""

from dataclasses import dataclass
from typing import Any

from fhir.resources.R4B.biologicallyderivedproduct import BiologicallyDerivedProduct
from fhir.resources.R4B.device import Device
from fhir.resources.R4B.location import Location
from fhir.resources.R4B.supplyrequest import SupplyRequest
from pydantic import ValidationError

from app.core.enums import AlertResourceType, WsEventType
from app.fhir.client import get_meta_tag
from app.fhir.constants import TENANT_TAG_SYSTEM, extract_reference_id
from app.fhir.exceptions import FhirValidationError
from app.fhir.mappers import (
    bed_to_dto,
    blood_to_dto,
    is_bed,
    is_ward,
    oxygen_to_dto,
    reservation_to_dto,
    ward_to_dto,
)


@dataclass(frozen=True)
class ParsedWebhookEvent:
    """Résultat métier (sans fuite FHIR) issu du parsing d'une ressource webhook."""

    ignored: bool
    ignore_reason: str | None = None
    organization_id: str | None = None
    event_type: WsEventType | None = None
    alert_resource_type: AlertResourceType | None = None
    payload: dict[str, Any] | None = None


def _parse_single_resource(
    raw: dict[str, Any],
    *,
    internal_source_urn: str,
) -> ParsedWebhookEvent:
    resource_type = raw.get("resourceType")
    if not isinstance(resource_type, str) or not resource_type:
        raise FhirValidationError("Champ resourceType manquant dans le payload webhook")

    meta = raw.get("meta")
    if isinstance(meta, dict):
        source = meta.get("source")
        if isinstance(source, str) and source == internal_source_urn:
            return ParsedWebhookEvent(ignored=True, ignore_reason="self_origin")

    try:
        if resource_type == "Location":
            loc = Location.model_validate(raw)
            org_id = extract_reference_id(
                loc.managingOrganization.reference if loc.managingOrganization else None
            )
            if not org_id:
                return ParsedWebhookEvent(ignored=True, ignore_reason="missing_tenant")
            if is_bed(loc):
                bed_dto = bed_to_dto(loc)
                return ParsedWebhookEvent(
                    ignored=False,
                    organization_id=org_id,
                    event_type=WsEventType.BED_UPDATED,
                    alert_resource_type=AlertResourceType.BED,
                    payload=bed_dto.model_dump(mode="json"),
                )
            if is_ward(loc):
                ward_dto = ward_to_dto(loc)
                return ParsedWebhookEvent(
                    ignored=False,
                    organization_id=org_id,
                    event_type=WsEventType.WARD_UPDATED,
                    alert_resource_type=None,
                    payload=ward_dto.model_dump(mode="json"),
                )
            return ParsedWebhookEvent(ignored=True, ignore_reason="non_ward_or_bed_location")

        if resource_type == "Device":
            dev = Device.model_validate(raw)
            org_id = extract_reference_id(dev.owner.reference if dev.owner else None)
            if not org_id:
                return ParsedWebhookEvent(ignored=True, ignore_reason="missing_tenant")
            oxygen_dto = oxygen_to_dto(dev)
            return ParsedWebhookEvent(
                ignored=False,
                organization_id=org_id,
                event_type=WsEventType.OXYGEN_UPDATED,
                alert_resource_type=AlertResourceType.OXYGEN,
                payload=oxygen_dto.model_dump(mode="json"),
            )

        if resource_type == "BiologicallyDerivedProduct":
            prod = BiologicallyDerivedProduct.model_validate(raw)
            org_id = extract_reference_id(get_meta_tag(prod, TENANT_TAG_SYSTEM))
            if not org_id:
                return ParsedWebhookEvent(ignored=True, ignore_reason="missing_tenant")
            blood_dto = blood_to_dto(prod)
            return ParsedWebhookEvent(
                ignored=False,
                organization_id=org_id,
                event_type=WsEventType.BLOOD_UPDATED,
                alert_resource_type=AlertResourceType.BLOOD,
                payload=blood_dto.model_dump(mode="json"),
            )

        if resource_type == "SupplyRequest":
            req = SupplyRequest.model_validate(raw)
            org_id = extract_reference_id(get_meta_tag(req, TENANT_TAG_SYSTEM))
            if not org_id:
                return ParsedWebhookEvent(ignored=True, ignore_reason="missing_tenant")
            res_dto = reservation_to_dto(req)
            return ParsedWebhookEvent(
                ignored=False,
                organization_id=org_id,
                event_type=WsEventType.RESERVATION_UPDATED,
                alert_resource_type=AlertResourceType(res_dto.resource_type.value),
                payload=res_dto.model_dump(mode="json"),
            )
    except ValidationError as exc:
        raise FhirValidationError(f"Payload FHIR {resource_type} invalide") from exc

    return ParsedWebhookEvent(ignored=True, ignore_reason="unsupported_resource")


def parse_fhir_webhook_payload(
    raw_payload: dict[str, Any],
    *,
    internal_source_urn: str,
) -> list[ParsedWebhookEvent]:
    """Parse une ressource FHIR unitaire ou un `Bundle` reçu via webhook."""
    if raw_payload.get("resourceType") == "Bundle":
        entries = raw_payload.get("entry")
        if not isinstance(entries, list):
            return []
        events: list[ParsedWebhookEvent] = []
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("resource"), dict):
                events.append(
                    _parse_single_resource(
                        entry["resource"],
                        internal_source_urn=internal_source_urn,
                    )
                )
        return events

    return [_parse_single_resource(raw_payload, internal_source_urn=internal_source_urn)]

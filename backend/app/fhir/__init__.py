"""Couche confinée d'accès et de mapping HAPI FHIR R4B."""

from app.fhir.client import FhirClient
from app.fhir.constants import normalize_org_id
from app.fhir.exceptions import (
    FhirConflictError,
    FhirError,
    FhirNotFoundError,
    FhirUpstreamError,
    FhirValidationError,
)
from app.fhir.gateway import FhirGateway
from app.fhir.webhook_parser import ParsedWebhookEvent, parse_fhir_webhook_payload

__all__ = [
    "FhirClient",
    "FhirConflictError",
    "FhirError",
    "FhirGateway",
    "FhirNotFoundError",
    "FhirUpstreamError",
    "FhirValidationError",
    "ParsedWebhookEvent",
    "normalize_org_id",
    "parse_fhir_webhook_payload",
]

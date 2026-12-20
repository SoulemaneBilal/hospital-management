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

__all__ = [
    "FhirClient",
    "FhirConflictError",
    "FhirError",
    "FhirGateway",
    "FhirNotFoundError",
    "FhirUpstreamError",
    "FhirValidationError",
    "normalize_org_id",
]

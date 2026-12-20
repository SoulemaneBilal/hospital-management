"""Constantes, systèmes de codage FHIR R4 et utilitaires de normalisation."""

TENANT_TAG_SYSTEM = "urn:hms:tenant"

LOCATION_PHYSICAL_TYPE_SYSTEM = "http://terminology.hl7.org/CodeSystem/location-physical-type"
WARD_PHYSICAL_TYPE_CODE = "wa"
BED_PHYSICAL_TYPE_CODE = "bd"

BED_OPERATIONAL_STATUS_SYSTEM = "http://terminology.hl7.org/CodeSystem/v2-0116"
BED_STATUS_TAG_SYSTEM = "urn:hms:bed-status"
BED_ROOM_IDENTIFIER_SYSTEM = "urn:hms:bed-room"

OXYGEN_TYPE_SYSTEM = "urn:hms:oxygen-type"
OXYGEN_STATUS_TAG_SYSTEM = "urn:hms:oxygen-status"
DEVICE_PROPERTY_SYSTEM = "urn:hms:device-property"
LEVEL_PERCENT_PROPERTY_CODE = "level-percent"
UCUM_SYSTEM = "http://unitsofmeasure.org"

BLOOD_GROUP_SYSTEM = "urn:hms:blood-group"
BLOOD_COMPONENT_SYSTEM = "urn:hms:blood-component"
BLOOD_STATUS_TAG_SYSTEM = "urn:hms:blood-status"
BLOOD_LOT_IDENTIFIER_SYSTEM = "urn:hms:blood-lot"

RESERVATION_ITEM_SYSTEM = "urn:hms:reservation-item"
RESERVATION_KIND_TAG_SYSTEM = "urn:hms:reservation-resource-type"
RESERVATION_TARGET_TAG_SYSTEM = "urn:hms:reservation-target"
RESERVATION_BENEFICIARY_IDENTIFIER_SYSTEM = "urn:hms:reservation-beneficiary"


def normalize_org_id(org_id: str) -> str:
    """Retourne l'identifiant nu d'une Organization FHIR (sans le préfixe `Organization/`)."""
    cleaned = org_id.strip()
    if cleaned.startswith("Organization/"):
        return cleaned.removeprefix("Organization/")
    return cleaned


def org_reference(org_id: str) -> str:
    """Retourne la référence FHIR canonique `Organization/{id}`."""
    return f"Organization/{normalize_org_id(org_id)}"


def tenant_tag_query(org_id: str) -> str:
    """Retourne la valeur du paramètre de recherche FHIR `_tag` pour un tenant."""
    return f"{TENANT_TAG_SYSTEM}|{org_reference(org_id)}"


def extract_reference_id(reference: str | None) -> str | None:
    """Extrait l'identifiant nu d'une référence FHIR (`Type/id` -> `id`)."""
    if not reference:
        return None
    parts = reference.strip().split("/")
    return parts[-1] if parts and parts[-1] else None

"""Mapper FHIR R4B `Location` <-> DTOs `WardOut` (wa) et `BedOut` (bd)."""

from fhir.resources.R4B.codeableconcept import CodeableConcept
from fhir.resources.R4B.coding import Coding
from fhir.resources.R4B.identifier import Identifier
from fhir.resources.R4B.location import Location
from fhir.resources.R4B.reference import Reference

from app.core.enums import BedStatus
from app.fhir.client import get_meta_tag, remove_meta_tag, upsert_meta_tag
from app.fhir.constants import (
    BED_OPERATIONAL_STATUS_SYSTEM,
    BED_PHYSICAL_TYPE_CODE,
    BED_ROOM_IDENTIFIER_SYSTEM,
    BED_STATUS_TAG_SYSTEM,
    LOCATION_PHYSICAL_TYPE_SYSTEM,
    WARD_PHYSICAL_TYPE_CODE,
    extract_reference_id,
    org_reference,
)
from app.schemas.bed import BedCreate, BedOut, BedUpdate
from app.schemas.ward import WardCreate, WardOut, WardUpdate

_BED_STATUS_TO_HL7: dict[BedStatus, tuple[str, str]] = {
    BedStatus.FREE: ("U", "Unoccupied"),
    BedStatus.OCCUPIED: ("O", "Occupied"),
    BedStatus.CLEANING: ("H", "Housekeeping"),
    BedStatus.CLOSED: ("C", "Closed"),
    BedStatus.RESERVED: ("K", "Isolated"),
}

_HL7_TO_BED_STATUS: dict[str, BedStatus] = {
    "U": BedStatus.FREE,
    "O": BedStatus.OCCUPIED,
    "H": BedStatus.CLEANING,
    "C": BedStatus.CLOSED,
    "K": BedStatus.RESERVED,
}


def _has_physical_type(location: Location, expected_code: str) -> bool:
    if location.physicalType is None or not location.physicalType.coding:
        return False
    return any(coding.code == expected_code for coding in location.physicalType.coding)


def is_ward(location: Location) -> bool:
    """Retourne True si la `Location` représente un service hospitalier (`physicalType=wa`)."""
    return _has_physical_type(location, WARD_PHYSICAL_TYPE_CODE)


def is_bed(location: Location) -> bool:
    """Retourne True si la `Location` représente un lit (`physicalType=bd`)."""
    return _has_physical_type(location, BED_PHYSICAL_TYPE_CODE)


def build_ward_location(payload: WardCreate, tenant_id: str) -> Location:
    """Construit une `Location` FHIR de type service (`physicalType=wa`)."""
    description = payload.description.strip() if payload.description else None
    return Location(
        status="active",
        mode="instance",
        name=payload.name.strip(),
        description=description or None,
        physicalType=CodeableConcept(
            coding=[
                Coding(
                    system=LOCATION_PHYSICAL_TYPE_SYSTEM,
                    code=WARD_PHYSICAL_TYPE_CODE,
                    display="Ward",
                )
            ]
        ),
        managingOrganization=Reference(reference=org_reference(tenant_id)),
    )


def update_ward_location(existing: Location, payload: WardUpdate) -> Location:
    """Applique une mise à jour partielle sur un service hospitalier (`Location`)."""
    if payload.name is not None:
        existing.name = payload.name.strip()
    if payload.description is not None:
        cleaned = payload.description.strip()
        existing.description = cleaned or None
    return existing


def ward_to_dto(location: Location) -> WardOut:
    """Convertit une `Location` service en DTO métier `WardOut`."""
    org_id = extract_reference_id(
        location.managingOrganization.reference if location.managingOrganization else None
    )
    return WardOut(
        id=str(location.id or ""),
        organization_fhir_id=org_id or "",
        name=str(location.name or ""),
        description=str(location.description) if location.description else None,
    )


def apply_bed_status(location: Location, status: BedStatus) -> Location:
    """Met à jour `operationalStatus` (HL7 v2-0116) et le tag métier de statut d'un lit."""
    code, display = _BED_STATUS_TO_HL7[status]
    location.operationalStatus = Coding(
        system=BED_OPERATIONAL_STATUS_SYSTEM,
        code=code,
        display=display,
    )
    if status == BedStatus.RESERVED:
        upsert_meta_tag(location, BED_STATUS_TAG_SYSTEM, BedStatus.RESERVED.value)
    else:
        remove_meta_tag(location, BED_STATUS_TAG_SYSTEM)
    return location


def _resolve_bed_status(location: Location) -> BedStatus:
    op_code = (
        str(location.operationalStatus.code).upper()
        if location.operationalStatus and location.operationalStatus.code
        else None
    )
    if op_code in ("U", "H", "C"):
        return _HL7_TO_BED_STATUS[op_code]
    if op_code == "K":
        return BedStatus.RESERVED

    tag_status = get_meta_tag(location, BED_STATUS_TAG_SYSTEM)
    if tag_status == BedStatus.RESERVED.value:
        return BedStatus.RESERVED

    if op_code in _HL7_TO_BED_STATUS:
        return _HL7_TO_BED_STATUS[op_code]
    return BedStatus.FREE


def _set_room_number(location: Location, room_number: str | None) -> None:
    existing_ids = [
        ident for ident in (location.identifier or []) if ident.system != BED_ROOM_IDENTIFIER_SYSTEM
    ]
    cleaned = room_number.strip() if room_number else ""
    if cleaned:
        existing_ids.append(Identifier(system=BED_ROOM_IDENTIFIER_SYSTEM, value=cleaned))
    location.identifier = existing_ids or None


def _get_room_number(location: Location) -> str | None:
    for ident in location.identifier or []:
        if ident.system == BED_ROOM_IDENTIFIER_SYSTEM and ident.value:
            return str(ident.value)
    return None


def build_bed_location(
    payload: BedCreate,
    tenant_id: str,
    *,
    ward_name: str,
) -> Location:
    """Construit une `Location` FHIR de type lit (`physicalType=bd`)."""
    location = Location(
        status="active",
        mode="instance",
        name=payload.name.strip(),
        physicalType=CodeableConcept(
            coding=[
                Coding(
                    system=LOCATION_PHYSICAL_TYPE_SYSTEM,
                    code=BED_PHYSICAL_TYPE_CODE,
                    display="Bed",
                )
            ]
        ),
        managingOrganization=Reference(reference=org_reference(tenant_id)),
        partOf=Reference(reference=f"Location/{payload.ward_id}", display=ward_name),
    )
    _set_room_number(location, payload.room_number)
    return apply_bed_status(location, payload.status)


def update_bed_location(
    existing: Location,
    payload: BedUpdate,
    *,
    ward_name: str | None = None,
) -> Location:
    """Applique une mise à jour partielle des métadonnées d'un lit (`Location`)."""
    if payload.name is not None:
        existing.name = payload.name.strip()
    if payload.ward_id is not None:
        existing.partOf = Reference(
            reference=f"Location/{payload.ward_id}",
            display=ward_name,
        )
    if payload.room_number is not None:
        _set_room_number(existing, payload.room_number)
    return existing


def bed_to_dto(location: Location) -> BedOut:
    """Convertit une `Location` lit en DTO métier `BedOut`."""
    org_id = extract_reference_id(
        location.managingOrganization.reference if location.managingOrganization else None
    )
    ward_id = extract_reference_id(location.partOf.reference if location.partOf else None)
    ward_name = (
        str(location.partOf.display) if location.partOf and location.partOf.display else None
    )

    return BedOut(
        id=str(location.id or ""),
        organization_fhir_id=org_id or "",
        name=str(location.name or ""),
        ward_id=ward_id,
        ward_name=ward_name,
        room_number=_get_room_number(location),
        status=_resolve_bed_status(location),
    )

"""Mappers bidirectionnels entre modèles `fhir.resources.R4B` et DTO métier."""

from app.fhir.mappers.blood import (
    apply_blood_status,
    blood_to_dto,
    build_blood_resource,
    update_blood_resource,
)
from app.fhir.mappers.device import (
    apply_oxygen_status,
    build_oxygen_device,
    oxygen_to_dto,
    update_oxygen_device,
)
from app.fhir.mappers.location import (
    apply_bed_status,
    bed_to_dto,
    build_bed_location,
    build_ward_location,
    is_bed,
    is_ward,
    update_bed_location,
    update_ward_location,
    ward_to_dto,
)
from app.fhir.mappers.organization import (
    build_organization_resource,
    organization_to_dto,
    update_organization_resource,
)
from app.fhir.mappers.reservation import (
    build_supply_delivery,
    build_supply_request,
    reservation_to_dto,
    set_supply_request_status,
)

__all__ = [
    "apply_bed_status",
    "apply_blood_status",
    "apply_oxygen_status",
    "bed_to_dto",
    "blood_to_dto",
    "build_bed_location",
    "build_blood_resource",
    "build_organization_resource",
    "build_oxygen_device",
    "build_supply_delivery",
    "build_supply_request",
    "build_ward_location",
    "is_bed",
    "is_ward",
    "organization_to_dto",
    "oxygen_to_dto",
    "reservation_to_dto",
    "set_supply_request_status",
    "update_bed_location",
    "update_blood_resource",
    "update_organization_resource",
    "update_oxygen_device",
    "update_ward_location",
    "ward_to_dto",
]

"""Mapper FHIR R4B `Device` <-> DTO métier `OxygenDeviceOut`."""

from decimal import Decimal

from fhir.resources.R4B.codeableconcept import CodeableConcept
from fhir.resources.R4B.coding import Coding
from fhir.resources.R4B.device import Device, DeviceDeviceName, DeviceProperty
from fhir.resources.R4B.quantity import Quantity
from fhir.resources.R4B.reference import Reference

from app.core.enums import OxygenDeviceStatus, OxygenDeviceType
from app.fhir.client import get_meta_tag, upsert_meta_tag
from app.fhir.constants import (
    DEVICE_PROPERTY_SYSTEM,
    LEVEL_PERCENT_PROPERTY_CODE,
    OXYGEN_STATUS_TAG_SYSTEM,
    OXYGEN_TYPE_SYSTEM,
    UCUM_SYSTEM,
    extract_reference_id,
    org_reference,
)
from app.schemas.oxygen import OxygenDeviceCreate, OxygenDeviceOut, OxygenDeviceUpdate


def _set_level_percent(device: Device, level_percent: int | None) -> None:
    remaining = [
        prop
        for prop in (device.property or [])
        if not (
            prop.type
            and prop.type.coding
            and any(
                c.system == DEVICE_PROPERTY_SYSTEM and c.code == LEVEL_PERCENT_PROPERTY_CODE
                for c in prop.type.coding
            )
        )
    ]
    if level_percent is not None:
        remaining.append(
            DeviceProperty(
                type=CodeableConcept(
                    coding=[
                        Coding(
                            system=DEVICE_PROPERTY_SYSTEM,
                            code=LEVEL_PERCENT_PROPERTY_CODE,
                            display="Oxygen level percentage",
                        )
                    ]
                ),
                valueQuantity=[
                    Quantity(
                        value=Decimal(level_percent),
                        unit="%",
                        system=UCUM_SYSTEM,
                        code="%",
                    )
                ],
            )
        )
    device.property = remaining or None


def _get_level_percent(device: Device) -> int | None:
    for prop in device.property or []:
        if (
            prop.type
            and prop.type.coding
            and any(
                c.system == DEVICE_PROPERTY_SYSTEM and c.code == LEVEL_PERCENT_PROPERTY_CODE
                for c in prop.type.coding
            )
            and prop.valueQuantity
            and prop.valueQuantity[0].value is not None
        ):
            return int(prop.valueQuantity[0].value)
    return None


def apply_oxygen_status(
    device: Device,
    status: OxygenDeviceStatus,
    *,
    level_percent: int | None = None,
) -> Device:
    """Met à jour le statut FHIR/métier et optionnellement le niveau d'un `Device`."""
    device.status = (
        "active"
        if status
        in (OxygenDeviceStatus.AVAILABLE, OxygenDeviceStatus.IN_USE, OxygenDeviceStatus.RESERVED)
        else "inactive"
    )
    upsert_meta_tag(device, OXYGEN_STATUS_TAG_SYSTEM, status.value)
    if level_percent is not None:
        _set_level_percent(device, level_percent)
    return device


def _resolve_oxygen_status(device: Device) -> OxygenDeviceStatus:
    tag_val = get_meta_tag(device, OXYGEN_STATUS_TAG_SYSTEM)
    if device.status == "inactive":
        if tag_val == OxygenDeviceStatus.MAINTENANCE.value:
            return OxygenDeviceStatus.MAINTENANCE
        return OxygenDeviceStatus.OUT_OF_SERVICE

    if tag_val:
        try:
            parsed = OxygenDeviceStatus(tag_val)
            if parsed in (
                OxygenDeviceStatus.AVAILABLE,
                OxygenDeviceStatus.IN_USE,
                OxygenDeviceStatus.RESERVED,
            ):
                return parsed
        except ValueError:
            pass
    return OxygenDeviceStatus.AVAILABLE


def _resolve_oxygen_type(device: Device) -> OxygenDeviceType:
    if device.type and device.type.coding:
        for coding in device.type.coding:
            if coding.system == OXYGEN_TYPE_SYSTEM and coding.code:
                try:
                    return OxygenDeviceType(str(coding.code))
                except ValueError:
                    pass
    return OxygenDeviceType.CONCENTRATOR


def build_oxygen_device(
    payload: OxygenDeviceCreate,
    tenant_id: str,
    *,
    ward_name: str | None = None,
) -> Device:
    """Construit un `Device` FHIR R4B pour un équipement d'oxygénothérapie."""
    location_ref = (
        Reference(reference=f"Location/{payload.ward_id}", display=ward_name)
        if payload.ward_id
        else None
    )
    serial = payload.serial_number.strip() if payload.serial_number else None
    device = Device(
        deviceName=[DeviceDeviceName(name=payload.name.strip(), type="user-friendly-name")],
        serialNumber=serial or None,
        type=CodeableConcept(
            coding=[Coding(system=OXYGEN_TYPE_SYSTEM, code=payload.device_type.value)]
        ),
        owner=Reference(reference=org_reference(tenant_id)),
        location=location_ref,
    )
    return apply_oxygen_status(device, payload.status, level_percent=payload.level_percent)


def update_oxygen_device(
    existing: Device,
    payload: OxygenDeviceUpdate,
    *,
    ward_name: str | None = None,
) -> Device:
    """Applique une mise à jour partielle sur un `Device` d'oxygène."""
    if payload.name is not None:
        existing.deviceName = [
            DeviceDeviceName(name=payload.name.strip(), type="user-friendly-name")
        ]
    if payload.device_type is not None:
        existing.type = CodeableConcept(
            coding=[Coding(system=OXYGEN_TYPE_SYSTEM, code=payload.device_type.value)]
        )
    if payload.serial_number is not None:
        cleaned = payload.serial_number.strip()
        existing.serialNumber = cleaned or None
    if payload.ward_id is not None:
        cleaned_ward = payload.ward_id.strip()
        existing.location = (
            Reference(reference=f"Location/{cleaned_ward}", display=ward_name)
            if cleaned_ward
            else None
        )
    if payload.level_percent is not None:
        _set_level_percent(existing, payload.level_percent)
    return existing


def oxygen_to_dto(device: Device) -> OxygenDeviceOut:
    """Convertit un `Device` FHIR en DTO métier `OxygenDeviceOut`."""
    name = ""
    if device.deviceName:
        name = str(device.deviceName[0].name or "")
    org_id = extract_reference_id(device.owner.reference if device.owner else None)
    ward_id = extract_reference_id(device.location.reference if device.location else None)
    ward_name = (
        str(device.location.display) if device.location and device.location.display else None
    )

    return OxygenDeviceOut(
        id=str(device.id or ""),
        organization_fhir_id=org_id or "",
        name=name,
        device_type=_resolve_oxygen_type(device),
        serial_number=str(device.serialNumber) if device.serialNumber else None,
        ward_id=ward_id,
        ward_name=ward_name,
        status=_resolve_oxygen_status(device),
        level_percent=_get_level_percent(device),
    )

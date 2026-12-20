"""Schémas DTO métier pour les équipements d'oxygène (FHIR Device)."""

from pydantic import BaseModel, Field

from app.core.enums import OxygenDeviceStatus, OxygenDeviceType


class OxygenDeviceCreate(BaseModel):
    """Payload de création d'un équipement d'oxygène."""

    name: str = Field(min_length=1, max_length=255)
    device_type: OxygenDeviceType
    serial_number: str | None = Field(default=None, max_length=128)
    ward_id: str | None = Field(default=None, min_length=1, max_length=128)
    status: OxygenDeviceStatus = OxygenDeviceStatus.AVAILABLE
    level_percent: int | None = Field(default=None, ge=0, le=100)


class OxygenDeviceUpdate(BaseModel):
    """Payload de mise à jour partielle d'un équipement d'oxygène."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    device_type: OxygenDeviceType | None = None
    serial_number: str | None = Field(default=None, max_length=128)
    ward_id: str | None = Field(default=None, max_length=128)
    level_percent: int | None = Field(default=None, ge=0, le=100)


class OxygenStatusUpdate(BaseModel):
    """Payload de changement rapide de statut et/ou de niveau d'un équipement d'oxygène."""

    status: OxygenDeviceStatus
    level_percent: int | None = Field(default=None, ge=0, le=100)


class OxygenDeviceOut(BaseModel):
    """Représentation métier d'un équipement d'oxygène."""

    id: str
    organization_fhir_id: str
    name: str
    device_type: OxygenDeviceType
    serial_number: str | None = None
    ward_id: str | None = None
    ward_name: str | None = None
    status: OxygenDeviceStatus
    level_percent: int | None = None

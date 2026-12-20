"""Schémas DTO métier pour les lits (Location physicalType=bd)."""

from pydantic import BaseModel, Field

from app.core.enums import BedStatus


class BedCreate(BaseModel):
    """Payload de création d'un lit rattaché à un service."""

    name: str = Field(min_length=1, max_length=255)
    ward_id: str = Field(min_length=1, max_length=128)
    room_number: str | None = Field(default=None, max_length=64)
    status: BedStatus = BedStatus.FREE


class BedUpdate(BaseModel):
    """Payload de mise à jour partielle des métadonnées d'un lit."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    ward_id: str | None = Field(default=None, min_length=1, max_length=128)
    room_number: str | None = Field(default=None, max_length=64)


class BedStatusUpdate(BaseModel):
    """Payload de changement rapide de statut d'un lit en un clic."""

    status: BedStatus


class BedOut(BaseModel):
    """Représentation métier d'un lit."""

    id: str
    organization_fhir_id: str
    name: str
    ward_id: str | None = None
    ward_name: str | None = None
    room_number: str | None = None
    status: BedStatus

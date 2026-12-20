"""Schémas DTO métier pour les services hospitaliers (Location physicalType=wa)."""

from pydantic import BaseModel, Field


class WardCreate(BaseModel):
    """Payload de création d'un service hospitalier."""

    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=500)


class WardUpdate(BaseModel):
    """Payload de mise à jour partielle d'un service hospitalier."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=500)


class WardOut(BaseModel):
    """Représentation métier d'un service hospitalier."""

    id: str
    organization_fhir_id: str
    name: str
    description: str | None = None

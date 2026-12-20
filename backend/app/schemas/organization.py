"""Schémas DTO métier pour les établissements (tenants FHIR Organization)."""

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    """Payload de création d'un établissement."""

    name: str = Field(min_length=1, max_length=255)
    city: str | None = Field(default=None, max_length=128)
    active: bool = True


class OrganizationUpdate(BaseModel):
    """Payload de mise à jour partielle d'un établissement."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    city: str | None = Field(default=None, max_length=128)
    active: bool | None = None


class OrganizationOut(BaseModel):
    """Représentation métier d'un établissement."""

    id: str
    name: str
    active: bool
    city: str | None = None

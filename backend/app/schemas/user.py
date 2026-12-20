"""Schémas DTO pour les utilisateurs."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.enums import Role


class UserOut(BaseModel):
    """Représentation publique d'un utilisateur."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: Role
    organization_fhir_id: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserCreate(BaseModel):
    """Payload de création d'un utilisateur."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: Role
    organization_fhir_id: str | None = Field(default=None, max_length=128)


class UserUpdate(BaseModel):
    """Payload de mise à jour partielle d'un utilisateur."""

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: Role | None = None
    organization_fhir_id: str | None = Field(default=None, max_length=128)
    is_active: bool | None = None

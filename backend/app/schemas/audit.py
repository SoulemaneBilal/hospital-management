"""Schémas DTO pour le journal d'audit."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    """Entrée du journal d'audit applicatif."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_fhir_id: str | None
    user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_fhir_id: str | None
    details: dict[str, Any]
    created_at: datetime

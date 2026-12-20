"""Service d'enregistrement dans le journal d'audit applicatif."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    organization_fhir_id: str | None = None,
    user_id: uuid.UUID | None = None,
    resource_fhir_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Ajoute une entrée dans `audit_logs` sans valider immédiatement la transaction."""
    entry = AuditLog(
        organization_fhir_id=organization_fhir_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_fhir_id=resource_fhir_id,
        details=details or {},
    )
    db.add(entry)
    await db.flush()
    return entry

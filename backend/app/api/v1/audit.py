"""Routes de consultation du journal d'audit (`/api/v1/audit-logs`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.api.deps import DbSession, require_roles
from app.core.enums import Role
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas.audit import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["audit"])

AuditViewer = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]


@router.get("", response_model=list[AuditLogOut])
async def list_audit_logs(
    current_user: AuditViewer,
    db: DbSession,
    organization_fhir_id: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AuditLogOut]:
    """Retourne le journal d'audit paginé, isolé par établissement."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)

    if current_user.role == Role.PLATFORM_ADMIN:
        if organization_fhir_id is not None:
            stmt = stmt.where(AuditLog.organization_fhir_id == organization_fhir_id)
    else:
        stmt = stmt.where(AuditLog.organization_fhir_id == current_user.organization_fhir_id)

    result = await db.execute(stmt)
    return [AuditLogOut.model_validate(row) for row in result.scalars().all()]

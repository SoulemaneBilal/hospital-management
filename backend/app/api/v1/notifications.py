"""Routes de consultation et d'acquittement des notifications in-app (`/api/v1/notifications`)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, TenantId, WsManagerDep, require_roles
from app.core.enums import Role
from app.models.user import User
from app.schemas.alert import NotificationOut
from app.services import alert_service

router = APIRouter(prefix="/notifications", tags=["notifications"])

StaffUser = Annotated[
    User,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN, Role.STAFF_MANAGER)),
]


@router.get("", response_model=list[NotificationOut])
async def list_notifications(
    tenant_id: TenantId,
    db: DbSession,
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[NotificationOut]:
    """Liste les notifications in-app de l'établissement courant."""
    return await alert_service.list_notifications(
        db,
        tenant_id,
        unread_only=unread_only,
        limit=limit,
    )


@router.patch("/{notification_id}/read", response_model=NotificationOut)
async def mark_notification_read(
    notification_id: uuid.UUID,
    tenant_id: TenantId,
    current_user: StaffUser,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> NotificationOut:
    """Marque une notification comme lue/acquittée."""
    return await alert_service.mark_notification_read(
        db,
        tenant_id=tenant_id,
        actor=current_user,
        notification_id=notification_id,
        ws_manager=ws_manager,
    )


@router.post("/read-all", response_model=dict[str, int])
async def mark_all_notifications_read(
    tenant_id: TenantId,
    current_user: StaffUser,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> dict[str, int]:
    """Marque toutes les notifications non lues de l'établissement comme acquittées."""
    updated = await alert_service.mark_all_notifications_read(
        db,
        tenant_id=tenant_id,
        actor=current_user,
        ws_manager=ws_manager,
    )
    return {"updated": updated}

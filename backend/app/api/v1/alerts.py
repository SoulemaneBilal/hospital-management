"""Routes CRUD des règles d'alerte de seuils critiques (`/api/v1/alert-rules`)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, TenantId, require_roles
from app.core.enums import Role
from app.models.user import User
from app.schemas.alert import AlertRuleCreate, AlertRuleOut, AlertRuleUpdate
from app.services import alert_service

router = APIRouter(prefix="/alert-rules", tags=["alert-rules"])

AdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]


@router.get("", response_model=list[AlertRuleOut])
async def list_alert_rules(
    tenant_id: TenantId,
    db: DbSession,
) -> list[AlertRuleOut]:
    """Liste les règles de seuils critiques de l'établissement courant."""
    return await alert_service.list_alert_rules(db, tenant_id)


@router.post("", response_model=AlertRuleOut, status_code=status.HTTP_201_CREATED)
async def create_alert_rule(
    payload: AlertRuleCreate,
    tenant_id: TenantId,
    current_user: AdminUser,
    db: DbSession,
) -> AlertRuleOut:
    """Crée une nouvelle règle d'alerte de seuil critique."""
    return await alert_service.create_alert_rule(
        db,
        tenant_id=tenant_id,
        actor=current_user,
        payload=payload,
    )


@router.patch("/{rule_id}", response_model=AlertRuleOut)
async def update_alert_rule(
    rule_id: uuid.UUID,
    payload: AlertRuleUpdate,
    tenant_id: TenantId,
    current_user: AdminUser,
    db: DbSession,
) -> AlertRuleOut:
    """Met à jour une règle d'alerte existante."""
    return await alert_service.update_alert_rule(
        db,
        tenant_id=tenant_id,
        actor=current_user,
        rule_id=rule_id,
        payload=payload,
    )


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert_rule(
    rule_id: uuid.UUID,
    tenant_id: TenantId,
    current_user: AdminUser,
    db: DbSession,
) -> Response:
    """Supprime une règle d'alerte."""
    await alert_service.delete_alert_rule(
        db,
        tenant_id=tenant_id,
        actor=current_user,
        rule_id=rule_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

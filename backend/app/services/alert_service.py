"""Service métier des règles d'alerte de seuils et des notifications in-app."""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AlertResourceType,
    BedStatus,
    BloodProductStatus,
    OxygenDeviceStatus,
    ResourceType,
    WsEventType,
)
from app.fhir.gateway import FhirGateway
from app.models.alert import AlertRule, InAppNotification
from app.models.user import User
from app.schemas.alert import AlertRuleCreate, AlertRuleOut, AlertRuleUpdate, NotificationOut
from app.services.audit_service import record_audit_log
from app.ws.manager import ConnectionManager


async def list_alert_rules(db: AsyncSession, tenant_id: str) -> list[AlertRuleOut]:
    """Liste les règles d'alerte configurées pour un établissement."""
    stmt = (
        select(AlertRule)
        .where(AlertRule.organization_fhir_id == tenant_id)
        .order_by(AlertRule.created_at.desc())
    )
    result = await db.execute(stmt)
    return [AlertRuleOut.model_validate(rule) for rule in result.scalars().all()]


async def create_alert_rule(
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    payload: AlertRuleCreate,
) -> AlertRuleOut:
    """Crée une règle de seuil critique et journalise l'action."""
    rule = AlertRule(
        organization_fhir_id=tenant_id,
        resource_type=payload.resource_type,
        filter_key=payload.filter_key,
        filter_value=payload.filter_value,
        min_available=payload.min_available,
        severity=payload.severity,
        is_active=payload.is_active,
    )
    db.add(rule)
    await db.flush()
    await record_audit_log(
        db,
        action="ALERT_RULE_CREATED",
        resource_type=ResourceType.ALERT_RULE,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=str(rule.id),
        details={
            "resource_type": rule.resource_type.value,
            "filter_key": rule.filter_key,
            "filter_value": rule.filter_value,
            "min_available": rule.min_available,
            "severity": rule.severity.value,
        },
    )
    await db.commit()
    await db.refresh(rule)
    return AlertRuleOut.model_validate(rule)


async def update_alert_rule(
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    rule_id: uuid.UUID,
    payload: AlertRuleUpdate,
) -> AlertRuleOut:
    """Met à jour une règle d'alerte appartenant au tenant."""
    rule = await db.get(AlertRule, rule_id)
    if rule is None or rule.organization_fhir_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Règle d'alerte introuvable",
        )

    if payload.min_available is not None:
        rule.min_available = payload.min_available
    if payload.severity is not None:
        rule.severity = payload.severity
    if payload.is_active is not None:
        rule.is_active = payload.is_active

    await record_audit_log(
        db,
        action="ALERT_RULE_UPDATED",
        resource_type=ResourceType.ALERT_RULE,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=str(rule.id),
        details={
            "min_available": rule.min_available,
            "severity": rule.severity.value,
            "is_active": rule.is_active,
        },
    )
    await db.commit()
    await db.refresh(rule)
    return AlertRuleOut.model_validate(rule)


async def delete_alert_rule(
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    rule_id: uuid.UUID,
) -> None:
    """Supprime une règle d'alerte appartenant au tenant."""
    rule = await db.get(AlertRule, rule_id)
    if rule is None or rule.organization_fhir_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Règle d'alerte introuvable",
        )

    await db.delete(rule)
    await record_audit_log(
        db,
        action="ALERT_RULE_DELETED",
        resource_type=ResourceType.ALERT_RULE,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=str(rule_id),
        details={"resource_type": rule.resource_type.value},
    )
    await db.commit()


async def list_notifications(
    db: AsyncSession,
    tenant_id: str,
    *,
    unread_only: bool = False,
    limit: int = 50,
) -> list[NotificationOut]:
    """Liste les notifications in-app d'un établissement."""
    stmt = (
        select(InAppNotification)
        .where(InAppNotification.organization_fhir_id == tenant_id)
        .order_by(InAppNotification.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        stmt = stmt.where(InAppNotification.is_read.is_(False))
    result = await db.execute(stmt)
    return [NotificationOut.model_validate(item) for item in result.scalars().all()]


async def mark_notification_read(
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    notification_id: uuid.UUID,
    ws_manager: ConnectionManager | None = None,
) -> NotificationOut:
    """Acquitte une notification in-app et diffuse sa mise à jour en WebSocket."""
    notif = await db.get(InAppNotification, notification_id)
    if notif is None or notif.organization_fhir_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification introuvable",
        )

    if not notif.is_read:
        notif.is_read = True
        notif.acknowledged_at = datetime.now(UTC)
        notif.acknowledged_by_user_id = actor.id
        await db.commit()
        await db.refresh(notif)

    dto = NotificationOut.model_validate(notif)
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.NOTIFICATION_UPDATED,
            dto.model_dump(mode="json"),
        )
    return dto


async def mark_all_notifications_read(
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    ws_manager: ConnectionManager | None = None,
) -> int:
    """Acquitte toutes les notifications non lues d'un établissement."""
    stmt = select(InAppNotification).where(
        InAppNotification.organization_fhir_id == tenant_id,
        InAppNotification.is_read.is_(False),
    )
    result = await db.execute(stmt)
    unread = list(result.scalars().all())
    if not unread:
        return 0

    now = datetime.now(UTC)
    for notif in unread:
        notif.is_read = True
        notif.acknowledged_at = now
        notif.acknowledged_by_user_id = actor.id

    await db.commit()

    if ws_manager is not None:
        for notif in unread:
            await ws_manager.broadcast_event(
                tenant_id,
                WsEventType.NOTIFICATION_UPDATED,
                NotificationOut.model_validate(notif).model_dump(mode="json"),
            )
    return len(unread)


def _format_rule_scope(rule: AlertRule) -> str:
    if rule.filter_key and rule.filter_value:
        return f" ({rule.filter_key}={rule.filter_value})"
    return ""


async def evaluate_alerts_for_resource(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    resource_type: AlertResourceType,
    ws_manager: ConnectionManager | None = None,
) -> list[NotificationOut]:
    """Évalue les règles d'alerte actives pour un `(tenant_id, resource_type)`.

    Crée une `InAppNotification` (avec déduplication anti-spam tant qu'une alerte
    non lue existe pour la même règle) et la diffuse immédiatement via WebSocket.
    """
    rules_stmt = select(AlertRule).where(
        AlertRule.organization_fhir_id == tenant_id,
        AlertRule.resource_type == resource_type,
        AlertRule.is_active.is_(True),
    )
    rules = list((await db.execute(rules_stmt)).scalars().all())
    if not rules:
        return []

    beds = await fhir.list_beds(tenant_id) if resource_type == AlertResourceType.BED else []
    oxygen = await fhir.list_oxygen(tenant_id) if resource_type == AlertResourceType.OXYGEN else []
    blood = await fhir.list_blood(tenant_id) if resource_type == AlertResourceType.BLOOD else []

    created_notifications: list[NotificationOut] = []

    for rule in rules:
        if resource_type == AlertResourceType.BED:
            available = sum(
                1
                for bed in beds
                if bed.status == BedStatus.FREE
                and (rule.filter_key != "ward_id" or bed.ward_id == rule.filter_value)
            )
        elif resource_type == AlertResourceType.OXYGEN:
            available = sum(
                1
                for dev in oxygen
                if dev.status == OxygenDeviceStatus.AVAILABLE
                and (
                    rule.filter_key is None
                    or (rule.filter_key == "device_type" and dev.device_type == rule.filter_value)
                    or (rule.filter_key == "ward_id" and dev.ward_id == rule.filter_value)
                )
            )
        else:
            available = sum(
                prod.quantity
                for prod in blood
                if prod.status == BloodProductStatus.AVAILABLE
                and (
                    rule.filter_key is None
                    or (rule.filter_key == "blood_group" and prod.blood_group == rule.filter_value)
                    or (rule.filter_key == "component" and prod.component == rule.filter_value)
                )
            )

        if available >= rule.min_available:
            continue

        existing_unread_stmt = (
            select(InAppNotification.id)
            .where(
                InAppNotification.alert_rule_id == rule.id,
                InAppNotification.is_read.is_(False),
            )
            .limit(1)
        )
        if (await db.execute(existing_unread_stmt)).scalar_one_or_none() is not None:
            continue

        scope = _format_rule_scope(rule)
        notif = InAppNotification(
            organization_fhir_id=tenant_id,
            alert_rule_id=rule.id,
            resource_type=resource_type,
            severity=rule.severity,
            title=f"Seuil {rule.severity.value} : {resource_type.value}{scope}",
            message=(
                f"Disponibilité actuelle : {available} "
                f"(seuil minimum configuré : {rule.min_available})."
            ),
            is_read=False,
        )
        db.add(notif)
        await db.flush()
        await db.commit()
        await db.refresh(notif)

        dto = NotificationOut.model_validate(notif)
        created_notifications.append(dto)
        if ws_manager is not None:
            await ws_manager.broadcast_event(
                tenant_id,
                WsEventType.NOTIFICATION_CREATED,
                dto.model_dump(mode="json"),
            )

    return created_notifications

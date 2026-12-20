"""Service métier pour les équipements d'oxygénothérapie (`Device`)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AlertResourceType,
    OxygenDeviceStatus,
    OxygenDeviceType,
    ResourceType,
    WsEventType,
)
from app.fhir.gateway import FhirGateway
from app.models.user import User
from app.schemas.oxygen import OxygenDeviceCreate, OxygenDeviceOut, OxygenDeviceUpdate
from app.services import alert_service
from app.services.audit_service import record_audit_log
from app.ws.manager import ConnectionManager


async def list_oxygen(
    fhir: FhirGateway,
    tenant_id: str,
    *,
    ward_id: str | None = None,
    device_type: OxygenDeviceType | None = None,
    status: OxygenDeviceStatus | None = None,
) -> list[OxygenDeviceOut]:
    """Liste les équipements d'oxygène d'un établissement."""
    return await fhir.list_oxygen(
        tenant_id,
        ward_id=ward_id,
        device_type=device_type,
        status=status,
    )


async def get_oxygen(
    fhir: FhirGateway,
    tenant_id: str,
    device_id: str,
) -> OxygenDeviceOut:
    """Retourne un équipement d'oxygène du tenant."""
    return await fhir.get_oxygen(tenant_id, device_id)


async def create_oxygen(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    payload: OxygenDeviceCreate,
    ws_manager: ConnectionManager | None = None,
) -> OxygenDeviceOut:
    """Crée un équipement d'oxygène rattaché optionnellement à un service du tenant."""
    ward_name: str | None = None
    if payload.ward_id is not None:
        ward = await fhir.get_ward(tenant_id, payload.ward_id)
        ward_name = ward.name

    created = await fhir.create_oxygen(tenant_id, payload, ward_name=ward_name)
    await record_audit_log(
        db,
        action="OXYGEN_CREATED",
        resource_type=ResourceType.OXYGEN,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=created.id,
        details={
            "name": created.name,
            "device_type": created.device_type.value,
            "status": created.status.value,
            "level_percent": created.level_percent,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.OXYGEN_CREATED,
            created.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.OXYGEN,
        ws_manager=ws_manager,
    )
    return created


async def update_oxygen(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    device_id: str,
    payload: OxygenDeviceUpdate,
    ws_manager: ConnectionManager | None = None,
) -> OxygenDeviceOut:
    """Met à jour les métadonnées d'un équipement d'oxygène."""
    ward_name: str | None = None
    if payload.ward_id is not None and payload.ward_id.strip():
        ward = await fhir.get_ward(tenant_id, payload.ward_id.strip())
        ward_name = ward.name

    updated = await fhir.update_oxygen(tenant_id, device_id, payload, ward_name=ward_name)
    await record_audit_log(
        db,
        action="OXYGEN_UPDATED",
        resource_type=ResourceType.OXYGEN,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "name": updated.name,
            "device_type": updated.device_type.value,
            "ward_id": updated.ward_id,
            "level_percent": updated.level_percent,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.OXYGEN_UPDATED,
            updated.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.OXYGEN,
        ws_manager=ws_manager,
    )
    return updated


async def update_oxygen_status(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    device_id: str,
    new_status: OxygenDeviceStatus,
    level_percent: int | None = None,
    ws_manager: ConnectionManager | None = None,
) -> OxygenDeviceOut:
    """Met à jour rapidement le statut et/ou le niveau d'un équipement d'oxygène."""
    updated, previous_status = await fhir.update_oxygen_status(
        tenant_id,
        device_id,
        new_status,
        level_percent=level_percent,
    )
    await record_audit_log(
        db,
        action="OXYGEN_STATUS_UPDATED",
        resource_type=ResourceType.OXYGEN,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "previous_status": previous_status.value,
            "new_status": updated.status.value,
            "level_percent": updated.level_percent,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.OXYGEN_UPDATED,
            updated.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.OXYGEN,
        ws_manager=ws_manager,
    )
    return updated


async def delete_oxygen(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    device_id: str,
    ws_manager: ConnectionManager | None = None,
) -> None:
    """Supprime un équipement d'oxygène."""
    device = await fhir.get_oxygen(tenant_id, device_id)
    await fhir.delete_oxygen(tenant_id, device_id)
    await record_audit_log(
        db,
        action="OXYGEN_DELETED",
        resource_type=ResourceType.OXYGEN,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=device.id,
        details={"name": device.name},
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.OXYGEN_DELETED,
            {"id": device.id},
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.OXYGEN,
        ws_manager=ws_manager,
    )

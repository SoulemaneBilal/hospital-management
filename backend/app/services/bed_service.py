"""Service métier pour les lits (`Location` physicalType=bd)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AlertResourceType, BedStatus, ResourceType, WsEventType
from app.fhir.gateway import FhirGateway
from app.models.user import User
from app.schemas.bed import BedCreate, BedOut, BedUpdate
from app.services import alert_service
from app.services.audit_service import record_audit_log
from app.ws.manager import ConnectionManager


async def list_beds(
    fhir: FhirGateway,
    tenant_id: str,
    *,
    ward_id: str | None = None,
    status: BedStatus | None = None,
) -> list[BedOut]:
    """Liste les lits d'un établissement avec filtres optionnels."""
    return await fhir.list_beds(tenant_id, ward_id=ward_id, status=status)


async def get_bed(fhir: FhirGateway, tenant_id: str, bed_id: str) -> BedOut:
    """Retourne un lit du tenant."""
    return await fhir.get_bed(tenant_id, bed_id)


async def create_bed(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    payload: BedCreate,
    ws_manager: ConnectionManager | None = None,
) -> BedOut:
    """Crée un lit rattaché à un service du même établissement."""
    ward = await fhir.get_ward(tenant_id, payload.ward_id)
    created = await fhir.create_bed(tenant_id, payload, ward_name=ward.name)
    await record_audit_log(
        db,
        action="BED_CREATED",
        resource_type=ResourceType.BED,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=created.id,
        details={
            "name": created.name,
            "ward_id": created.ward_id,
            "status": created.status.value,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BED_CREATED,
            created.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BED,
        ws_manager=ws_manager,
    )
    return created


async def update_bed(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    bed_id: str,
    payload: BedUpdate,
    ws_manager: ConnectionManager | None = None,
) -> BedOut:
    """Met à jour les métadonnées d'un lit (nom, service, chambre)."""
    ward_name: str | None = None
    if payload.ward_id is not None:
        ward = await fhir.get_ward(tenant_id, payload.ward_id)
        ward_name = ward.name

    updated = await fhir.update_bed(tenant_id, bed_id, payload, ward_name=ward_name)
    await record_audit_log(
        db,
        action="BED_UPDATED",
        resource_type=ResourceType.BED,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "name": updated.name,
            "ward_id": updated.ward_id,
            "room_number": updated.room_number,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BED_UPDATED,
            updated.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BED,
        ws_manager=ws_manager,
    )
    return updated


async def update_bed_status(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    bed_id: str,
    new_status: BedStatus,
    ws_manager: ConnectionManager | None = None,
) -> BedOut:
    """Met à jour le statut opérationnel d'un lit en un clic et journalise le changement."""
    updated, previous_status = await fhir.update_bed_status(tenant_id, bed_id, new_status)
    await record_audit_log(
        db,
        action="BED_STATUS_UPDATED",
        resource_type=ResourceType.BED,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "previous_status": previous_status.value,
            "new_status": updated.status.value,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BED_UPDATED,
            updated.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BED,
        ws_manager=ws_manager,
    )
    return updated


async def delete_bed(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    bed_id: str,
    ws_manager: ConnectionManager | None = None,
) -> None:
    """Supprime un lit et journalise l'opération."""
    bed = await fhir.get_bed(tenant_id, bed_id)
    await fhir.delete_bed(tenant_id, bed_id)
    await record_audit_log(
        db,
        action="BED_DELETED",
        resource_type=ResourceType.BED,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=bed.id,
        details={"name": bed.name},
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BED_DELETED,
            {"id": bed.id},
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BED,
        ws_manager=ws_manager,
    )

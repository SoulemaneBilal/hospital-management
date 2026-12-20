"""Service métier pour les services hospitaliers (`Location` physicalType=wa)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ResourceType, WsEventType
from app.fhir.exceptions import FhirConflictError
from app.fhir.gateway import FhirGateway
from app.models.user import User
from app.schemas.ward import WardCreate, WardOut, WardUpdate
from app.services.audit_service import record_audit_log
from app.ws.manager import ConnectionManager


async def list_wards(fhir: FhirGateway, tenant_id: str) -> list[WardOut]:
    """Liste les services hospitaliers d'un établissement."""
    return await fhir.list_wards(tenant_id)


async def get_ward(fhir: FhirGateway, tenant_id: str, ward_id: str) -> WardOut:
    """Retourne un service hospitalier du tenant."""
    return await fhir.get_ward(tenant_id, ward_id)


async def create_ward(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    payload: WardCreate,
    ws_manager: ConnectionManager | None = None,
) -> WardOut:
    """Crée un service hospitalier et journalise l'opération."""
    created = await fhir.create_ward(tenant_id, payload)
    await record_audit_log(
        db,
        action="WARD_CREATED",
        resource_type=ResourceType.WARD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=created.id,
        details={"name": created.name},
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.WARD_CREATED,
            created.model_dump(mode="json"),
        )
    return created


async def update_ward(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    ward_id: str,
    payload: WardUpdate,
    ws_manager: ConnectionManager | None = None,
) -> WardOut:
    """Met à jour un service hospitalier et journalise l'opération."""
    updated = await fhir.update_ward(tenant_id, ward_id, payload)
    await record_audit_log(
        db,
        action="WARD_UPDATED",
        resource_type=ResourceType.WARD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={"name": updated.name},
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.WARD_UPDATED,
            updated.model_dump(mode="json"),
        )
    return updated


async def delete_ward(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    ward_id: str,
    ws_manager: ConnectionManager | None = None,
) -> None:
    """Supprime un service hospitalier s'il ne contient plus aucun lit rattaché."""
    ward = await fhir.get_ward(tenant_id, ward_id)
    attached_beds = await fhir.list_beds(tenant_id, ward_id=ward_id)
    if attached_beds:
        raise FhirConflictError(
            "Impossible de supprimer un service auquel des lits sont encore rattachés"
        )
    await fhir.delete_ward(tenant_id, ward_id)
    await record_audit_log(
        db,
        action="WARD_DELETED",
        resource_type=ResourceType.WARD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=ward.id,
        details={"name": ward.name},
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.WARD_DELETED,
            {"id": ward.id},
        )

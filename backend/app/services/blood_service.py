"""Service métier pour les produits sanguins (`BiologicallyDerivedProduct`)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AlertResourceType,
    BloodComponent,
    BloodGroup,
    BloodProductStatus,
    ResourceType,
    WsEventType,
)
from app.fhir.gateway import FhirGateway
from app.models.user import User
from app.schemas.blood import BloodProductCreate, BloodProductOut, BloodProductUpdate
from app.services import alert_service
from app.services.audit_service import record_audit_log
from app.ws.manager import ConnectionManager


async def list_blood(
    fhir: FhirGateway,
    tenant_id: str,
    *,
    blood_group: BloodGroup | None = None,
    component: BloodComponent | None = None,
    status: BloodProductStatus | None = None,
) -> list[BloodProductOut]:
    """Liste les produits sanguins d'un établissement."""
    return await fhir.list_blood(
        tenant_id,
        blood_group=blood_group,
        component=component,
        status=status,
    )


async def get_blood(
    fhir: FhirGateway,
    tenant_id: str,
    product_id: str,
) -> BloodProductOut:
    """Retourne un produit sanguin du tenant."""
    return await fhir.get_blood(tenant_id, product_id)


async def create_blood(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    payload: BloodProductCreate,
    ws_manager: ConnectionManager | None = None,
) -> BloodProductOut:
    """Enregistre une poche ou un lot sanguin dans HAPI FHIR."""
    created = await fhir.create_blood(tenant_id, payload)
    await record_audit_log(
        db,
        action="BLOOD_CREATED",
        resource_type=ResourceType.BLOOD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=created.id,
        details={
            "blood_group": created.blood_group.value,
            "component": created.component.value,
            "quantity": created.quantity,
            "status": created.status.value,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BLOOD_CREATED,
            created.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BLOOD,
        ws_manager=ws_manager,
    )
    return created


async def update_blood(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    product_id: str,
    payload: BloodProductUpdate,
    ws_manager: ConnectionManager | None = None,
) -> BloodProductOut:
    """Met à jour les informations d'un produit sanguin."""
    updated = await fhir.update_blood(tenant_id, product_id, payload)
    await record_audit_log(
        db,
        action="BLOOD_UPDATED",
        resource_type=ResourceType.BLOOD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "blood_group": updated.blood_group.value,
            "component": updated.component.value,
            "quantity": updated.quantity,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BLOOD_UPDATED,
            updated.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BLOOD,
        ws_manager=ws_manager,
    )
    return updated


async def update_blood_status(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    product_id: str,
    new_status: BloodProductStatus,
    quantity: int | None = None,
    ws_manager: ConnectionManager | None = None,
) -> BloodProductOut:
    """Met à jour rapidement le statut et/ou la quantité d'un produit sanguin."""
    updated, previous_status = await fhir.update_blood_status(
        tenant_id,
        product_id,
        new_status,
        quantity=quantity,
    )
    await record_audit_log(
        db,
        action="BLOOD_STATUS_UPDATED",
        resource_type=ResourceType.BLOOD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "previous_status": previous_status.value,
            "new_status": updated.status.value,
            "quantity": updated.quantity,
        },
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BLOOD_UPDATED,
            updated.model_dump(mode="json"),
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BLOOD,
        ws_manager=ws_manager,
    )
    return updated


async def delete_blood(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    product_id: str,
    ws_manager: ConnectionManager | None = None,
) -> None:
    """Supprime un produit sanguin."""
    product = await fhir.get_blood(tenant_id, product_id)
    await fhir.delete_blood(tenant_id, product_id)
    await record_audit_log(
        db,
        action="BLOOD_DELETED",
        resource_type=ResourceType.BLOOD,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=product.id,
        details={"blood_group": product.blood_group.value},
    )
    await db.commit()
    if ws_manager is not None:
        await ws_manager.broadcast_event(
            tenant_id,
            WsEventType.BLOOD_DELETED,
            {"id": product.id},
        )
    await alert_service.evaluate_alerts_for_resource(
        fhir,
        db,
        tenant_id=tenant_id,
        resource_type=AlertResourceType.BLOOD,
        ws_manager=ws_manager,
    )

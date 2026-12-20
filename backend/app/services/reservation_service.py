"""Service métier pour les réservations temporaires (`SupplyRequest` / `SupplyDelivery`)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    BedStatus,
    BloodProductStatus,
    OxygenDeviceStatus,
    ReservableResourceType,
    ReservationStatus,
    ResourceType,
)
from app.fhir.exceptions import FhirConflictError, FhirValidationError
from app.fhir.gateway import FhirGateway
from app.models.user import User
from app.schemas.reservation import ReservationCreate, ReservationOut
from app.services.audit_service import record_audit_log


async def list_reservations(
    fhir: FhirGateway,
    tenant_id: str,
    *,
    status: ReservationStatus | None = None,
    resource_type: ReservableResourceType | None = None,
) -> list[ReservationOut]:
    """Liste les réservations d'un établissement."""
    return await fhir.list_reservations(
        tenant_id,
        status=status,
        resource_type=resource_type,
    )


async def get_reservation(
    fhir: FhirGateway,
    tenant_id: str,
    reservation_id: str,
) -> ReservationOut:
    """Retourne le détail d'une réservation du tenant."""
    return await fhir.get_reservation(tenant_id, reservation_id)


async def create_reservation(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    payload: ReservationCreate,
) -> ReservationOut:
    """Réserve temporairement un lit, un équipement d'oxygène ou un produit sanguin."""
    target_label: str | None = None

    if payload.resource_type == ReservableResourceType.BED:
        if payload.quantity != 1:
            raise FhirValidationError("La quantité doit être égale à 1 pour réserver un lit")
        bed = await fhir.get_bed(tenant_id, payload.target_fhir_id)
        if bed.status != BedStatus.FREE:
            raise FhirConflictError("Ce lit n'est pas disponible pour une réservation")
        await fhir.update_bed_status(tenant_id, bed.id, BedStatus.RESERVED)
        target_label = bed.name

    elif payload.resource_type == ReservableResourceType.OXYGEN:
        if payload.quantity != 1:
            raise FhirValidationError(
                "La quantité doit être égale à 1 pour réserver un équipement d'oxygène"
            )
        device = await fhir.get_oxygen(tenant_id, payload.target_fhir_id)
        if device.status != OxygenDeviceStatus.AVAILABLE:
            raise FhirConflictError("Cet équipement d'oxygène n'est pas disponible")
        await fhir.update_oxygen_status(tenant_id, device.id, OxygenDeviceStatus.RESERVED)
        target_label = device.name

    elif payload.resource_type == ReservableResourceType.BLOOD:
        product = await fhir.get_blood(tenant_id, payload.target_fhir_id)
        if product.status != BloodProductStatus.AVAILABLE or product.quantity < payload.quantity:
            raise FhirConflictError("Stock sanguin insuffisant ou indisponible pour réservation")
        if payload.quantity == product.quantity:
            await fhir.update_blood_status(
                tenant_id,
                product.id,
                BloodProductStatus.RESERVED,
                quantity=product.quantity,
            )
        else:
            await fhir.update_blood_status(
                tenant_id,
                product.id,
                BloodProductStatus.AVAILABLE,
                quantity=product.quantity - payload.quantity,
            )
        target_label = f"{product.blood_group.value} ({product.component.value})"

    created = await fhir.create_reservation(tenant_id, payload, target_label=target_label)
    await record_audit_log(
        db,
        action="RESERVATION_CREATED",
        resource_type=ResourceType.RESERVATION,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=created.id,
        details={
            "target_resource_type": created.resource_type.value,
            "target_fhir_id": created.target_fhir_id,
            "quantity": created.quantity,
            "reserved_for": created.reserved_for,
        },
    )
    await db.commit()
    return created


async def fulfill_reservation(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    reservation_id: str,
) -> ReservationOut:
    """Confirme l'utilisation d'une réservation active et crée un `SupplyDelivery`."""
    reservation = await fhir.get_reservation(tenant_id, reservation_id)
    if reservation.status != ReservationStatus.ACTIVE:
        raise FhirConflictError("Seule une réservation active peut être confirmée")

    if reservation.resource_type == ReservableResourceType.BED:
        await fhir.update_bed_status(tenant_id, reservation.target_fhir_id, BedStatus.OCCUPIED)
    elif reservation.resource_type == ReservableResourceType.OXYGEN:
        await fhir.update_oxygen_status(
            tenant_id,
            reservation.target_fhir_id,
            OxygenDeviceStatus.IN_USE,
        )
    elif reservation.resource_type == ReservableResourceType.BLOOD:
        product = await fhir.get_blood(tenant_id, reservation.target_fhir_id)
        if product.status == BloodProductStatus.RESERVED:
            await fhir.update_blood_status(
                tenant_id,
                product.id,
                BloodProductStatus.DISTRIBUTED,
                quantity=0,
            )

    delivery_id = await fhir.create_supply_delivery(tenant_id, reservation)
    updated = await fhir.update_reservation_status(
        tenant_id,
        reservation.id,
        ReservationStatus.FULFILLED,
    )
    await record_audit_log(
        db,
        action="RESERVATION_FULFILLED",
        resource_type=ResourceType.RESERVATION,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "target_resource_type": updated.resource_type.value,
            "target_fhir_id": updated.target_fhir_id,
            "supply_delivery_fhir_id": delivery_id,
        },
    )
    await db.commit()
    return updated


async def cancel_reservation(
    fhir: FhirGateway,
    db: AsyncSession,
    *,
    tenant_id: str,
    actor: User,
    reservation_id: str,
) -> ReservationOut:
    """Annule une réservation active et remet la ressource cible disponible."""
    reservation = await fhir.get_reservation(tenant_id, reservation_id)
    if reservation.status != ReservationStatus.ACTIVE:
        raise FhirConflictError("Seule une réservation active peut être annulée")

    if reservation.resource_type == ReservableResourceType.BED:
        await fhir.update_bed_status(tenant_id, reservation.target_fhir_id, BedStatus.FREE)
    elif reservation.resource_type == ReservableResourceType.OXYGEN:
        await fhir.update_oxygen_status(
            tenant_id,
            reservation.target_fhir_id,
            OxygenDeviceStatus.AVAILABLE,
        )
    elif reservation.resource_type == ReservableResourceType.BLOOD:
        product = await fhir.get_blood(tenant_id, reservation.target_fhir_id)
        if product.status == BloodProductStatus.RESERVED:
            await fhir.update_blood_status(
                tenant_id,
                product.id,
                BloodProductStatus.AVAILABLE,
                quantity=product.quantity,
            )
        else:
            await fhir.update_blood_status(
                tenant_id,
                product.id,
                BloodProductStatus.AVAILABLE,
                quantity=product.quantity + reservation.quantity,
            )

    updated = await fhir.update_reservation_status(
        tenant_id,
        reservation.id,
        ReservationStatus.CANCELLED,
    )
    await record_audit_log(
        db,
        action="RESERVATION_CANCELLED",
        resource_type=ResourceType.RESERVATION,
        organization_fhir_id=tenant_id,
        user_id=actor.id,
        resource_fhir_id=updated.id,
        details={
            "target_resource_type": updated.resource_type.value,
            "target_fhir_id": updated.target_fhir_id,
        },
    )
    await db.commit()
    return updated

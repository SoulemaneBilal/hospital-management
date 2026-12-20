"""Routes des réservations temporaires (`/api/v1/reservations`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, FhirGatewayDep, TenantId, WsManagerDep, require_roles
from app.core.enums import ReservableResourceType, ReservationStatus, Role
from app.models.user import User
from app.schemas.reservation import ReservationCreate, ReservationOut
from app.services import reservation_service

router = APIRouter(prefix="/reservations", tags=["reservations"])

StaffUser = Annotated[
    User,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN, Role.STAFF_MANAGER)),
]


@router.get("", response_model=list[ReservationOut])
async def list_reservations(
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
    reservation_status: Annotated[ReservationStatus | None, Query(alias="status")] = None,
    resource_type: Annotated[ReservableResourceType | None, Query()] = None,
) -> list[ReservationOut]:
    """Liste les réservations de l'établissement courant."""
    return await reservation_service.list_reservations(
        fhir,
        tenant_id,
        status=reservation_status,
        resource_type=resource_type,
    )


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
async def create_reservation(
    payload: ReservationCreate,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> ReservationOut:
    """Crée une réservation temporaire sur un lit, un équipement d'oxygène ou du sang."""
    return await reservation_service.create_reservation(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.get("/{reservation_id}", response_model=ReservationOut)
async def get_reservation(
    reservation_id: str,
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
) -> ReservationOut:
    """Retourne le détail d'une réservation."""
    return await reservation_service.get_reservation(fhir, tenant_id, reservation_id)


@router.post("/{reservation_id}/fulfill", response_model=ReservationOut)
async def fulfill_reservation(
    reservation_id: str,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> ReservationOut:
    """Confirme l'utilisation d'une réservation active (crée un `SupplyDelivery`)."""
    return await reservation_service.fulfill_reservation(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        reservation_id=reservation_id,
        ws_manager=ws_manager,
    )


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
async def cancel_reservation(
    reservation_id: str,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> ReservationOut:
    """Annule une réservation active et remet la ressource cible disponible."""
    return await reservation_service.cancel_reservation(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        reservation_id=reservation_id,
        ws_manager=ws_manager,
    )

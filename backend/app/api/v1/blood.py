"""Routes CRUD et mise à jour rapide des produits sanguins (`/api/v1/blood`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, FhirGatewayDep, TenantId, WsManagerDep, require_roles
from app.core.enums import BloodComponent, BloodGroup, BloodProductStatus, Role
from app.models.user import User
from app.schemas.blood import (
    BloodProductCreate,
    BloodProductOut,
    BloodProductUpdate,
    BloodStatusUpdate,
)
from app.services import blood_service

router = APIRouter(prefix="/blood", tags=["blood"])

AdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]
StaffUser = Annotated[
    User,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN, Role.STAFF_MANAGER)),
]


@router.get("", response_model=list[BloodProductOut])
async def list_blood(
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
    blood_group: Annotated[BloodGroup | None, Query()] = None,
    component: Annotated[BloodComponent | None, Query()] = None,
    product_status: Annotated[BloodProductStatus | None, Query(alias="status")] = None,
) -> list[BloodProductOut]:
    """Liste les produits sanguins de l'établissement courant."""
    return await blood_service.list_blood(
        fhir,
        tenant_id,
        blood_group=blood_group,
        component=component,
        status=product_status,
    )


@router.post("", response_model=BloodProductOut, status_code=status.HTTP_201_CREATED)
async def create_blood(
    payload: BloodProductCreate,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> BloodProductOut:
    """Enregistre une poche ou un lot de produits sanguins."""
    return await blood_service.create_blood(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.get("/{product_id}", response_model=BloodProductOut)
async def get_blood(
    product_id: str,
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
) -> BloodProductOut:
    """Retourne le détail d'un produit sanguin."""
    return await blood_service.get_blood(fhir, tenant_id, product_id)


@router.patch("/{product_id}", response_model=BloodProductOut)
async def update_blood(
    product_id: str,
    payload: BloodProductUpdate,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> BloodProductOut:
    """Met à jour les informations d'un produit sanguin."""
    return await blood_service.update_blood(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        product_id=product_id,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.patch("/{product_id}/status", response_model=BloodProductOut)
async def update_blood_status(
    product_id: str,
    payload: BloodStatusUpdate,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> BloodProductOut:
    """Met à jour rapidement le statut et/ou la quantité d'un produit sanguin."""
    return await blood_service.update_blood_status(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        product_id=product_id,
        new_status=payload.status,
        quantity=payload.quantity,
        ws_manager=ws_manager,
    )


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_blood(
    product_id: str,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> Response:
    """Supprime un produit sanguin."""
    await blood_service.delete_blood(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        product_id=product_id,
        ws_manager=ws_manager,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

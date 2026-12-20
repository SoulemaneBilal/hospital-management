"""Routes CRUD des services hospitaliers (`/api/v1/wards`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, FhirGatewayDep, TenantId, WsManagerDep, require_roles
from app.core.enums import Role
from app.models.user import User
from app.schemas.ward import WardCreate, WardOut, WardUpdate
from app.services import ward_service

router = APIRouter(prefix="/wards", tags=["wards"])

AdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]


@router.get("", response_model=list[WardOut])
async def list_wards(
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
) -> list[WardOut]:
    """Liste les services hospitaliers de l'établissement courant."""
    return await ward_service.list_wards(fhir, tenant_id)


@router.post("", response_model=WardOut, status_code=status.HTTP_201_CREATED)
async def create_ward(
    payload: WardCreate,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> WardOut:
    """Crée un service hospitalier dans l'établissement courant."""
    return await ward_service.create_ward(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.get("/{ward_id}", response_model=WardOut)
async def get_ward(
    ward_id: str,
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
) -> WardOut:
    """Retourne le détail d'un service hospitalier."""
    return await ward_service.get_ward(fhir, tenant_id, ward_id)


@router.patch("/{ward_id}", response_model=WardOut)
async def update_ward(
    ward_id: str,
    payload: WardUpdate,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> WardOut:
    """Met à jour un service hospitalier."""
    return await ward_service.update_ward(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        ward_id=ward_id,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.delete("/{ward_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ward(
    ward_id: str,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> Response:
    """Supprime un service hospitalier (refusé si des lits y sont encore rattachés)."""
    await ward_service.delete_ward(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        ward_id=ward_id,
        ws_manager=ws_manager,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

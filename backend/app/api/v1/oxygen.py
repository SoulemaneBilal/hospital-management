"""Routes CRUD et mise à jour rapide des équipements d'oxygène (`/api/v1/oxygen`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, FhirGatewayDep, TenantId, WsManagerDep, require_roles
from app.core.enums import OxygenDeviceStatus, OxygenDeviceType, Role
from app.models.user import User
from app.schemas.oxygen import (
    OxygenDeviceCreate,
    OxygenDeviceOut,
    OxygenDeviceUpdate,
    OxygenStatusUpdate,
)
from app.services import oxygen_service

router = APIRouter(prefix="/oxygen", tags=["oxygen"])

AdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]
StaffUser = Annotated[
    User,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN, Role.STAFF_MANAGER)),
]


@router.get("", response_model=list[OxygenDeviceOut])
async def list_oxygen(
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
    ward_id: Annotated[str | None, Query()] = None,
    device_type: Annotated[OxygenDeviceType | None, Query()] = None,
    device_status: Annotated[OxygenDeviceStatus | None, Query(alias="status")] = None,
) -> list[OxygenDeviceOut]:
    """Liste les équipements d'oxygène de l'établissement courant."""
    return await oxygen_service.list_oxygen(
        fhir,
        tenant_id,
        ward_id=ward_id,
        device_type=device_type,
        status=device_status,
    )


@router.post("", response_model=OxygenDeviceOut, status_code=status.HTTP_201_CREATED)
async def create_oxygen(
    payload: OxygenDeviceCreate,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> OxygenDeviceOut:
    """Ajoute un équipement d'oxygénothérapie dans l'établissement courant."""
    return await oxygen_service.create_oxygen(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.get("/{device_id}", response_model=OxygenDeviceOut)
async def get_oxygen(
    device_id: str,
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
) -> OxygenDeviceOut:
    """Retourne le détail d'un équipement d'oxygène."""
    return await oxygen_service.get_oxygen(fhir, tenant_id, device_id)


@router.patch("/{device_id}", response_model=OxygenDeviceOut)
async def update_oxygen(
    device_id: str,
    payload: OxygenDeviceUpdate,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> OxygenDeviceOut:
    """Met à jour les métadonnées d'un équipement d'oxygène."""
    return await oxygen_service.update_oxygen(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        device_id=device_id,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.patch("/{device_id}/status", response_model=OxygenDeviceOut)
async def update_oxygen_status(
    device_id: str,
    payload: OxygenStatusUpdate,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> OxygenDeviceOut:
    """Met à jour rapidement le statut et/ou le niveau d'un équipement d'oxygène."""
    return await oxygen_service.update_oxygen_status(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        device_id=device_id,
        new_status=payload.status,
        level_percent=payload.level_percent,
        ws_manager=ws_manager,
    )


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_oxygen(
    device_id: str,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> Response:
    """Supprime un équipement d'oxygène."""
    await oxygen_service.delete_oxygen(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        device_id=device_id,
        ws_manager=ws_manager,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

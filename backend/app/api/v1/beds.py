"""Routes CRUD et changement rapide de statut des lits (`/api/v1/beds`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, FhirGatewayDep, TenantId, WsManagerDep, require_roles
from app.core.enums import BedStatus, Role
from app.models.user import User
from app.schemas.bed import BedCreate, BedOut, BedStatusUpdate, BedUpdate
from app.services import bed_service

router = APIRouter(prefix="/beds", tags=["beds"])

AdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]
StaffUser = Annotated[
    User,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN, Role.STAFF_MANAGER)),
]


@router.get("", response_model=list[BedOut])
async def list_beds(
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
    ward_id: Annotated[str | None, Query()] = None,
    bed_status: Annotated[BedStatus | None, Query(alias="status")] = None,
) -> list[BedOut]:
    """Liste les lits de l'établissement courant avec filtres optionnels par service et statut."""
    return await bed_service.list_beds(fhir, tenant_id, ward_id=ward_id, status=bed_status)


@router.post("", response_model=BedOut, status_code=status.HTTP_201_CREATED)
async def create_bed(
    payload: BedCreate,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> BedOut:
    """Crée un lit rattaché à un service de l'établissement courant."""
    return await bed_service.create_bed(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.get("/{bed_id}", response_model=BedOut)
async def get_bed(
    bed_id: str,
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
) -> BedOut:
    """Retourne le détail d'un lit."""
    return await bed_service.get_bed(fhir, tenant_id, bed_id)


@router.patch("/{bed_id}", response_model=BedOut)
async def update_bed(
    bed_id: str,
    payload: BedUpdate,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> BedOut:
    """Met à jour les métadonnées d'un lit (nom, service, chambre)."""
    return await bed_service.update_bed(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        bed_id=bed_id,
        payload=payload,
        ws_manager=ws_manager,
    )


@router.patch("/{bed_id}/status", response_model=BedOut)
async def update_bed_status(
    bed_id: str,
    payload: BedStatusUpdate,
    tenant_id: TenantId,
    current_user: StaffUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> BedOut:
    """Change le statut opérationnel d'un lit en un clic."""
    return await bed_service.update_bed_status(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        bed_id=bed_id,
        new_status=payload.status,
        ws_manager=ws_manager,
    )


@router.delete("/{bed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bed(
    bed_id: str,
    tenant_id: TenantId,
    current_user: AdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> Response:
    """Supprime un lit."""
    await bed_service.delete_bed(
        fhir,
        db,
        tenant_id=tenant_id,
        actor=current_user,
        bed_id=bed_id,
        ws_manager=ws_manager,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

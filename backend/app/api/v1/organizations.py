"""Routes de gestion des établissements (`/api/v1/organizations`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, DbSession, FhirGatewayDep, require_roles
from app.core.enums import ResourceType, Role
from app.fhir.constants import normalize_org_id
from app.models.user import User
from app.schemas.organization import OrganizationCreate, OrganizationOut, OrganizationUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations", tags=["organizations"])

PlatformAdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN))]


@router.get("", response_model=list[OrganizationOut])
async def list_organizations(
    current_user: CurrentUser,
    fhir: FhirGatewayDep,
) -> list[OrganizationOut]:
    """Liste tous les établissements (PLATFORM_ADMIN) ou l'établissement de l'utilisateur."""
    if current_user.role == Role.PLATFORM_ADMIN:
        return await fhir.list_organizations()

    if not current_user.organization_fhir_id:
        return []
    org = await fhir.get_organization(normalize_org_id(current_user.organization_fhir_id))
    return [org]


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreate,
    current_user: PlatformAdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
) -> OrganizationOut:
    """Crée un nouvel établissement dans HAPI FHIR (réservé à PLATFORM_ADMIN)."""
    created = await fhir.create_organization(payload)
    await record_audit_log(
        db,
        action="ORGANIZATION_CREATED",
        resource_type=ResourceType.ORGANIZATION,
        organization_fhir_id=created.id,
        user_id=current_user.id,
        resource_fhir_id=created.id,
        details={"name": created.name, "city": created.city},
    )
    await db.commit()
    return created


@router.get("/{org_id}", response_model=OrganizationOut)
async def get_organization(
    org_id: str,
    current_user: CurrentUser,
    fhir: FhirGatewayDep,
) -> OrganizationOut:
    """Retourne le détail d'un établissement."""
    normalized = normalize_org_id(org_id)
    if current_user.role != Role.PLATFORM_ADMIN:
        user_org = (
            normalize_org_id(current_user.organization_fhir_id)
            if current_user.organization_fhir_id
            else None
        )
        if user_org != normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Accès interdit à un autre établissement",
            )
    return await fhir.get_organization(normalized)


@router.patch("/{org_id}", response_model=OrganizationOut)
async def update_organization(
    org_id: str,
    payload: OrganizationUpdate,
    current_user: PlatformAdminUser,
    fhir: FhirGatewayDep,
    db: DbSession,
) -> OrganizationOut:
    """Met à jour un établissement dans HAPI FHIR (réservé à PLATFORM_ADMIN)."""
    normalized = normalize_org_id(org_id)
    updated = await fhir.update_organization(normalized, payload)
    await record_audit_log(
        db,
        action="ORGANIZATION_UPDATED",
        resource_type=ResourceType.ORGANIZATION,
        organization_fhir_id=updated.id,
        user_id=current_user.id,
        resource_fhir_id=updated.id,
        details={"name": updated.name, "active": updated.active},
    )
    await db.commit()
    return updated

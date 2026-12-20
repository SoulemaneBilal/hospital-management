"""Routes de gestion des utilisateurs (`/api/v1/users`) avec isolation RBAC et tenant."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import DbSession, require_roles
from app.core.enums import ResourceType, Role
from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["users"])

AdminUser = Annotated[User, Depends(require_roles(Role.PLATFORM_ADMIN, Role.HOSPITAL_ADMIN))]


@router.get("", response_model=list[UserOut])
async def list_users(
    current_user: AdminUser,
    db: DbSession,
    organization_fhir_id: Annotated[str | None, Query()] = None,
) -> list[UserOut]:
    """Liste les utilisateurs (globaux pour PLATFORM_ADMIN, scopés au tenant sinon)."""
    stmt = select(User).order_by(User.created_at.desc())

    if current_user.role == Role.PLATFORM_ADMIN:
        if organization_fhir_id is not None:
            stmt = stmt.where(User.organization_fhir_id == organization_fhir_id)
    else:
        stmt = stmt.where(User.organization_fhir_id == current_user.organization_fhir_id)

    result = await db.execute(stmt)
    return [UserOut.model_validate(u) for u in result.scalars().all()]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    current_user: AdminUser,
    db: DbSession,
) -> UserOut:
    """Crée un utilisateur dans le respect des contraintes RBAC et multi-tenant."""
    normalized_email = payload.email.strip().lower()

    existing = await db.execute(select(User).where(User.email == normalized_email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Un utilisateur avec cet email existe déjà",
        )

    if current_user.role == Role.HOSPITAL_ADMIN:
        if payload.role == Role.PLATFORM_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Un administrateur d'établissement ne peut pas créer un PLATFORM_ADMIN",
            )
        if not current_user.organization_fhir_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Aucun établissement rattaché à votre compte",
            )
        if (
            payload.organization_fhir_id is not None
            and payload.organization_fhir_id != current_user.organization_fhir_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Impossible de créer un utilisateur dans un autre établissement",
            )
        target_org_id: str | None = current_user.organization_fhir_id
    else:
        if payload.role != Role.PLATFORM_ADMIN and not payload.organization_fhir_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="organization_fhir_id est requis pour ce rôle",
            )
        target_org_id = payload.organization_fhir_id

    user = User(
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        organization_fhir_id=target_org_id,
    )
    db.add(user)
    await db.flush()

    await record_audit_log(
        db,
        action="USER_CREATED",
        resource_type=ResourceType.USER,
        organization_fhir_id=target_org_id,
        user_id=current_user.id,
        resource_fhir_id=str(user.id),
        details={"email": user.email, "role": user.role.value},
    )
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    current_user: AdminUser,
    db: DbSession,
) -> UserOut:
    """Met à jour un utilisateur existant."""
    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur introuvable",
        )

    if current_user.role == Role.HOSPITAL_ADMIN:
        if target.organization_fhir_id != current_user.organization_fhir_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Accès interdit à un utilisateur d'un autre établissement",
            )
        if payload.role == Role.PLATFORM_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Impossible de promouvoir un utilisateur en PLATFORM_ADMIN",
            )
        if (
            payload.organization_fhir_id is not None
            and payload.organization_fhir_id != current_user.organization_fhir_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Impossible de déplacer un utilisateur vers un autre établissement",
            )

    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
    if payload.password is not None:
        target.hashed_password = hash_password(payload.password)
    if payload.role is not None:
        target.role = payload.role
    if payload.organization_fhir_id is not None and current_user.role == Role.PLATFORM_ADMIN:
        target.organization_fhir_id = payload.organization_fhir_id
    if payload.is_active is not None:
        target.is_active = payload.is_active

    if target.role != Role.PLATFORM_ADMIN and not target.organization_fhir_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="organization_fhir_id est requis pour ce rôle",
        )

    await record_audit_log(
        db,
        action="USER_UPDATED",
        resource_type=ResourceType.USER,
        organization_fhir_id=target.organization_fhir_id,
        user_id=current_user.id,
        resource_fhir_id=str(target.id),
        details={"role": target.role.value, "is_active": target.is_active},
    )
    await db.commit()
    await db.refresh(target)
    return UserOut.model_validate(target)

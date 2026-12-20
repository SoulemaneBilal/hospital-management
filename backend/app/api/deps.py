"""Dépendances FastAPI : base de données, authentification JWT, RBAC et tenant."""

import uuid
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.enums import Role
from app.core.security import InvalidTokenError, decode_access_token
from app.models.user import User

DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    db: DbSession,
    settings: AppSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> User:
    """Authentifie l'utilisateur courant à partir du Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials, settings)
        user_id = uuid.UUID(str(payload["sub"]))
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton d'accès invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur introuvable ou inactif",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(
    *allowed_roles: Role,
) -> Callable[[CurrentUser], Coroutine[Any, Any, User]]:
    """Construit une dépendance FastAPI vérifiant que le rôle est autorisé."""

    async def _role_checker(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permissions insuffisantes pour cette action",
            )
        return current_user

    return _role_checker


async def get_tenant_id(
    current_user: CurrentUser,
    x_organization_id: Annotated[str | None, Header(alias="X-Organization-Id")] = None,
) -> str:
    """Résout et vérifie l'identifiant FHIR d'établissement (isolation multi-tenant)."""
    if current_user.role == Role.PLATFORM_ADMIN:
        if not x_organization_id or not x_organization_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le header X-Organization-Id est requis pour PLATFORM_ADMIN",
            )
        return x_organization_id.strip()

    if not current_user.organization_fhir_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Aucun établissement rattaché à ce compte",
        )

    if (
        x_organization_id is not None
        and x_organization_id.strip() != current_user.organization_fhir_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès interdit à un autre établissement",
        )

    return current_user.organization_fhir_id


TenantId = Annotated[str, Depends(get_tenant_id)]

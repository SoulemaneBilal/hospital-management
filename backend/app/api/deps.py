"""Dépendances FastAPI : base de données, authentification JWT, RBAC, tenant et client FHIR."""

import uuid
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

import httpx
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.enums import Role
from app.core.security import InvalidTokenError, decode_access_token
from app.fhir.client import FhirClient
from app.fhir.constants import normalize_org_id
from app.fhir.gateway import FhirGateway
from app.models.user import User
from app.ws.manager import ConnectionManager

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
        return normalize_org_id(x_organization_id)

    if not current_user.organization_fhir_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Aucun établissement rattaché à ce compte",
        )

    user_org_id = normalize_org_id(current_user.organization_fhir_id)
    if x_organization_id is not None and normalize_org_id(x_organization_id) != user_org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès interdit à un autre établissement",
        )

    return user_org_id


TenantId = Annotated[str, Depends(get_tenant_id)]


def get_fhir_client(request: Request, settings: AppSettings) -> FhirClient:
    """Retourne un `FhirClient` réutilisant le pool HTTPX de l'application."""
    http_client: httpx.AsyncClient | None = getattr(
        request.app.state,
        "fhir_http_client",
        None,
    )
    if http_client is None:
        http_client = httpx.AsyncClient(timeout=httpx.Timeout(10.0))
        request.app.state.fhir_http_client = http_client

    return FhirClient(
        http_client=http_client,
        base_url=settings.fhir_base_url,
        source_urn=settings.fhir_source_urn,
    )


def get_fhir_gateway(
    fhir_client: Annotated[FhirClient, Depends(get_fhir_client)],
) -> FhirGateway:
    """Retourne la façade métier FHIR R4B."""
    return FhirGateway(fhir_client)


FhirGatewayDep = Annotated[FhirGateway, Depends(get_fhir_gateway)]


def get_ws_manager(request: Request) -> ConnectionManager:
    """Retourne le gestionnaire WebSocket multi-tenant de l'application."""
    manager: ConnectionManager = request.app.state.ws_manager
    return manager


WsManagerDep = Annotated[ConnectionManager, Depends(get_ws_manager)]

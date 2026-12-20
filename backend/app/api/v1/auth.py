"""Routes d'authentification JWT (`/api/v1/auth`) et mode démo 1-clic."""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.schemas.auth import (
    DemoAccountOut,
    DemoLoginRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenPairResponse,
)
from app.schemas.user import UserOut
from app.services.auth_service import (
    authenticate_demo_user,
    authenticate_user,
    issue_token_pair,
    list_demo_accounts,
    revoke_refresh_token,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenPairResponse)
async def login(
    payload: LoginRequest,
    db: DbSession,
    settings: AppSettings,
) -> TokenPairResponse:
    """Authentifie un utilisateur et retourne une paire Access/Refresh Token."""
    user = await authenticate_user(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
        )
    return await issue_token_pair(db, user, settings)


@router.get("/demo-accounts", response_model=list[DemoAccountOut])
async def demo_accounts(
    db: DbSession,
    settings: AppSettings,
) -> list[DemoAccountOut]:
    """Liste les comptes de démonstration cliquables (vide si `DEMO_MODE=false`)."""
    return await list_demo_accounts(db, settings)


@router.post("/demo-login", response_model=TokenPairResponse)
async def demo_login(
    payload: DemoLoginRequest,
    db: DbSession,
    settings: AppSettings,
) -> TokenPairResponse:
    """Connexion rapide en 1 clic sur un compte de démonstration (`DEMO_MODE=true`)."""
    return await authenticate_demo_user(db, payload.email, settings)


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    payload: RefreshRequest,
    db: DbSession,
    settings: AppSettings,
) -> TokenPairResponse:
    """Effectue une rotation du Refresh Token et émet de nouveaux jetons."""
    return await rotate_refresh_token(db, payload.refresh_token, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: LogoutRequest,
    db: DbSession,
) -> None:
    """Révoque le Refresh Token fourni."""
    await revoke_refresh_token(db, payload.refresh_token)


@router.get("/me", response_model=UserOut)
async def me(current_user: CurrentUser) -> UserOut:
    """Retourne le profil de l'utilisateur authentifié."""
    return UserOut.model_validate(current_user)

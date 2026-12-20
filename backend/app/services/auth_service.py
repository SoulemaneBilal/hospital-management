"""Service d'authentification, émission, rotation et révocation des jetons."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    verify_password,
)
from app.models.user import RefreshToken, User
from app.schemas.auth import TokenPairResponse
from app.schemas.user import UserOut


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    """Vérifie les identifiants et retourne l'utilisateur actif, ou None."""
    stmt = select(User).where(User.email == email.strip().lower())
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


async def issue_token_pair(
    db: AsyncSession,
    user: User,
    settings: Settings,
) -> TokenPairResponse:
    """Émet un Access Token JWT et un Refresh Token stocké hashé en base."""
    raw_refresh = generate_refresh_token()
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_token_expire_days),
    )
    db.add(refresh_row)
    await db.commit()

    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        organization_fhir_id=user.organization_fhir_id,
        settings=settings,
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        user=UserOut.model_validate(user),
    )


async def rotate_refresh_token(
    db: AsyncSession,
    raw_refresh_token: str,
    settings: Settings,
) -> TokenPairResponse:
    """Valide le refresh token, le révoque et émet une nouvelle paire (rotation)."""
    token_hash = hash_refresh_token(raw_refresh_token)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    result = await db.execute(stmt)
    token_row = result.scalar_one_or_none()

    now = datetime.now(UTC)
    if (
        token_row is None
        or token_row.revoked_at is not None
        or _ensure_utc(token_row.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token invalide, expiré ou révoqué",
        )

    user = await db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Compte utilisateur inactif ou introuvable",
        )

    token_row.revoked_at = now
    return await issue_token_pair(db, user, settings)


async def revoke_refresh_token(db: AsyncSession, raw_refresh_token: str) -> None:
    """Révoque un refresh token de manière idempotente."""
    token_hash = hash_refresh_token(raw_refresh_token)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    result = await db.execute(stmt)
    token_row = result.scalar_one_or_none()
    if token_row is not None and token_row.revoked_at is None:
        token_row.revoked_at = datetime.now(UTC)
        await db.commit()

"""Service d'authentification, émission, rotation, révocation et mode démo."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.demo import DEMO_PROFILE_BY_EMAIL, DEMO_PROFILES
from app.core.enums import ResourceType
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    verify_password,
)
from app.models.user import RefreshToken, User
from app.schemas.auth import DemoAccountOut, TokenPairResponse
from app.schemas.user import UserOut
from app.services.audit_service import record_audit_log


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


async def list_demo_accounts(
    db: AsyncSession,
    settings: Settings,
) -> list[DemoAccountOut]:
    """Retourne les comptes démo actifs (uniquement lorsque `DEMO_MODE=true`)."""
    if not settings.demo_mode:
        return []

    emails = [spec.email for spec in DEMO_PROFILES]
    stmt = select(User).where(User.email.in_(emails), User.is_active.is_(True))
    users_by_email = {u.email: u for u in (await db.execute(stmt)).scalars().all()}

    accounts: list[DemoAccountOut] = []
    for spec in DEMO_PROFILES:
        user = users_by_email.get(spec.email)
        if user is None:
            continue
        accounts.append(
            DemoAccountOut(
                email=user.email,
                full_name=user.full_name,
                role=user.role,
                organization_fhir_id=user.organization_fhir_id,
                organization_label=spec.organization_label,
                description=spec.description,
            )
        )
    return accounts


async def authenticate_demo_user(
    db: AsyncSession,
    email: str,
    settings: Settings,
) -> TokenPairResponse:
    """Connecte en 1 clic un compte du catalogue démo si `DEMO_MODE=true`."""
    if not settings.demo_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Le mode démonstration est désactivé",
        )

    normalized = email.strip().lower()
    if normalized not in DEMO_PROFILE_BY_EMAIL:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce compte n'est pas un compte de démonstration autorisé",
        )

    stmt = select(User).where(User.email == normalized)
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Compte de démonstration introuvable (exécutez `app.cli.seed_demo`)",
        )

    await record_audit_log(
        db,
        action="DEMO_LOGIN",
        resource_type=ResourceType.USER,
        organization_fhir_id=user.organization_fhir_id,
        user_id=user.id,
        resource_fhir_id=str(user.id),
        details={"email": user.email, "role": user.role.value},
    )
    return await issue_token_pair(db, user, settings)

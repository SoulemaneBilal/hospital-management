"""Utilitaires cryptographiques : Argon2, JWT Access Tokens et Refresh Tokens."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings
from app.core.enums import Role

_password_hash = PasswordHash.recommended()


class InvalidTokenError(Exception):
    """Erreur levée lorsqu'un jeton JWT est invalide ou expiré."""


def hash_password(password: str) -> str:
    """Hache un mot de passe en clair avec Argon2."""
    return _password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie qu'un mot de passe en clair correspond au hash stocké."""
    return _password_hash.verify(plain_password, hashed_password)


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: Role,
    organization_fhir_id: str | None,
    settings: Settings,
) -> str:
    """Génère un JWT d'accès de courte durée."""
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "org_id": organization_fhir_id,
        "type": "access",
        "iat": now,
        "exp": expire,
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Décode et valide un JWT d'accès."""
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Jeton invalide ou expiré") from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise InvalidTokenError("Type de jeton invalide")

    return payload


def generate_refresh_token() -> str:
    """Génère un jeton de rafraîchissement opaque à haute entropie."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    """Calcule l'empreinte SHA-256 d'un refresh token pour stockage sécurisé."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

"""Schémas DTO pour l'authentification JWT, les refresh tokens et le mode démo."""

from pydantic import BaseModel, EmailStr, Field

from app.core.enums import Role
from app.schemas.user import UserOut


class LoginRequest(BaseModel):
    """Identifiants de connexion."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class DemoLoginRequest(BaseModel):
    """Requête de connexion rapide sur un compte de démonstration autorisé."""

    email: EmailStr


class DemoAccountOut(BaseModel):
    """Métadonnées publiques d'un compte de démonstration cliquable."""

    email: EmailStr
    full_name: str
    role: Role
    organization_fhir_id: str | None = None
    organization_label: str
    description: str


class RefreshRequest(BaseModel):
    """Jeton de rafraîchissement à échanger."""

    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    """Jeton de rafraîchissement à révoquer."""

    refresh_token: str = Field(min_length=1)


class TokenPairResponse(BaseModel):
    """Paire de jetons émise lors du login ou du rafraîchissement."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
    user: UserOut

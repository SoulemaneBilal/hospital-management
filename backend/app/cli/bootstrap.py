"""Script CLI idempotent de bootstrap du premier PLATFORM_ADMIN."""

import argparse
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.core.enums import Role
from app.core.security import hash_password
from app.models.user import User


async def ensure_platform_admin(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
) -> tuple[User, bool]:
    """Crée un PLATFORM_ADMIN s'il n'existe pas déjà. Retourne (user, created)."""
    normalized_email = email.strip().lower()
    result = await db.execute(select(User).where(User.email == normalized_email))
    existing = result.scalar_one_or_none()
    if existing is not None:
        return existing, False

    user = User(
        email=normalized_email,
        hashed_password=hash_password(password),
        full_name=full_name.strip(),
        role=Role.PLATFORM_ADMIN,
        organization_fhir_id=None,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user, True


async def _run(email: str, password: str, full_name: str) -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        user, created = await ensure_platform_admin(
            session,
            email=email,
            password=password,
            full_name=full_name,
        )
        if created:
            print(f"PLATFORM_ADMIN créé : {user.email} (id={user.id})")
        else:
            print(f"Utilisateur déjà existant, aucune modification : {user.email}")


def main() -> None:
    """Point d'entrée CLI."""
    parser = argparse.ArgumentParser(
        description="Initialise le premier administrateur plateforme (PLATFORM_ADMIN).",
    )
    parser.add_argument("--email", required=True, help="Email du PLATFORM_ADMIN")
    parser.add_argument("--password", required=True, help="Mot de passe initial")
    parser.add_argument("--full-name", default="Platform Admin", help="Nom complet")
    args = parser.parse_args()

    asyncio.run(_run(args.email, args.password, args.full_name))


if __name__ == "__main__":
    main()

"""Fixtures Pytest pour les tests unitaires backend (SQLite async in-memory + respx)."""

from collections.abc import AsyncGenerator

import pytest
import respx
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.enums import Role
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.models import User
from tests.fhir_mock import InMemoryFhirServer


@pytest.fixture
def test_settings() -> Settings:
    """Paramètres déterministes isolés de l'environnement local."""
    return Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        fhir_base_url="http://fhir.test/fhir",
        fhir_webhook_secret="test-webhook-secret",  # pragma: allowlist secret  # noqa: S106
        jwt_secret_key="test-jwt-secret-key-for-unit-tests-only",  # pragma: allowlist secret  # noqa: S106
        jwt_access_token_expire_minutes=15,
        jwt_refresh_token_expire_days=7,
    )


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession]:
    """Fournit une session SQLite async en mémoire avec schéma fraîchement créé."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def fhir_server(test_settings: Settings) -> AsyncGenerator[InMemoryFhirServer]:
    """Intercepte les appels HAPI FHIR via un serveur en mémoire `respx`."""
    server = InMemoryFhirServer(base_url=test_settings.fhir_base_url)
    with respx.mock(assert_all_called=False) as mock_router:
        server.mount(mock_router)
        yield server


@pytest.fixture
async def client(
    db_session: AsyncSession,
    test_settings: Settings,
) -> AsyncGenerator[AsyncClient]:
    """Client HTTP ASGI branché sur l'app FastAPI avec DB et settings de test."""
    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    fhir_http = getattr(app.state, "fhir_http_client", None)
    if fhir_http is not None:
        await fhir_http.aclose()


async def seed_user(
    db_session: AsyncSession,
    *,
    email: str,
    password: str,
    role: Role,
    organization_fhir_id: str | None = None,
    full_name: str = "Test User",
    is_active: bool = True,
) -> User:
    """Insère un utilisateur de test en base."""
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
        organization_fhir_id=organization_fhir_id,
        is_active=is_active,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


def auth_headers_for(
    user: User,
    settings: Settings,
    *,
    organization_id: str | None = None,
) -> dict[str, str]:
    """Génère les headers `Authorization` (et optionnellement `X-Organization-Id`)."""
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        organization_fhir_id=user.organization_fhir_id,
        settings=settings,
    )
    headers = {"Authorization": f"Bearer {token}"}
    if organization_id is not None:
        headers["X-Organization-Id"] = organization_id
    return headers

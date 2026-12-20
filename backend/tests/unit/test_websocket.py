"""Tests unitaires WebSocket temps réel (`/ws/{organization_id}`), auth JWT et diffusion."""

import asyncio
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.enums import Role
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.models.user import User
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


def _build_ws_test_app(
    tmp_path: Path,
) -> tuple[
    TestClient,
    Settings,
    async_sessionmaker[AsyncSession],
    InMemoryFhirServer,
    respx.MockRouter,
]:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'ws_test.db'}"
    engine = create_async_engine(db_url)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async def _init_schema() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init_schema())

    settings = Settings(
        database_url=db_url,
        fhir_base_url="http://fhir.test/fhir",
        fhir_webhook_secret="ws-webhook-secret",  # pragma: allowlist secret  # noqa: S106
        jwt_secret_key="ws-jwt-secret-key-for-unit-tests-only",  # pragma: allowlist secret  # noqa: S106
    )

    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings

    fhir_server = InMemoryFhirServer(base_url=settings.fhir_base_url)
    mock_router = respx.mock(assert_all_called=False)
    mock_router.start()
    fhir_server.mount(mock_router)

    return TestClient(app), settings, session_factory, fhir_server, mock_router


def _insert_user(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    email: str,
    role: Role,
    org_id: str | None,
) -> User:
    async def _create() -> User:
        async with session_factory() as session:
            user = User(
                email=email,
                hashed_password=hash_password(TEST_PASS),
                full_name=email,
                role=role,
                organization_fhir_id=org_id,
                is_active=True,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user

    return asyncio.run(_create())


def test_websocket_auth_isolation_and_realtime_broadcasts(tmp_path: Path) -> None:
    tc, settings, session_factory, fhir_server, mock_router = _build_ws_test_app(tmp_path)
    try:
        root_user = _insert_user(
            session_factory,
            email="root@hms.local",
            role=Role.PLATFORM_ADMIN,
            org_id=None,
        )
        admin_a = _insert_user(
            session_factory,
            email="admin@a.local",
            role=Role.HOSPITAL_ADMIN,
            org_id="org-a",
        )
        staff_b = _insert_user(
            session_factory,
            email="staff@b.local",
            role=Role.STAFF_MANAGER,
            org_id="org-b",
        )

        tok_root = create_access_token(
            user_id=root_user.id,
            role=root_user.role,
            organization_fhir_id=None,
            settings=settings,
        )
        tok_a = create_access_token(
            user_id=admin_a.id,
            role=admin_a.role,
            organization_fhir_id="org-a",
            settings=settings,
        )
        tok_b = create_access_token(
            user_id=staff_b.id,
            role=staff_b.role,
            organization_fhir_id="org-b",
            settings=settings,
        )

        with tc:
            # 1. Sans token -> fermeture 1008
            with (
                pytest.raises(WebSocketDisconnect) as exc_missing,
                tc.websocket_connect("/ws/org-a"),
            ):
                pass
            assert exc_missing.value.code == 1008

            # 2. Cross-tenant (staff_b sur org-a) -> fermeture 1008
            with (
                pytest.raises(WebSocketDisconnect) as exc_cross,
                tc.websocket_connect(f"/ws/org-a?token={tok_b}"),
            ):
                pass
            assert exc_cross.value.code == 1008

            # 3. PLATFORM_ADMIN autorisé sur org-a + ping/PONG
            with tc.websocket_connect(f"/ws/org-a?token={tok_root}") as ws_root:
                hello = ws_root.receive_json()
                assert hello["type"] == "CONNECTED"
                assert hello["organization_id"] == "org-a"
                ws_root.send_text("ping")
                assert ws_root.receive_json() == {"type": "PONG"}

            # 4. Diffusion temps réel interne + alerte de seuil + webhook externe
            h_a = {"Authorization": f"Bearer {tok_a}"}
            ward = tc.post("/api/v1/wards", json={"name": "Réa"}, headers=h_a).json()
            bed = tc.post(
                "/api/v1/beds",
                json={"name": "Lit R1", "ward_id": ward["id"], "status": "FREE"},
                headers=h_a,
            ).json()
            tc.post(
                "/api/v1/alert-rules",
                json={"resource_type": "BED", "min_available": 1, "severity": "CRITICAL"},
                headers=h_a,
            )

            with tc.websocket_connect(f"/ws/org-a?token={tok_a}") as ws_a:
                assert ws_a.receive_json()["type"] == "CONNECTED"

                # Mutation interne -> BED_UPDATED (internal) + NOTIFICATION_CREATED
                patch_res = tc.patch(
                    f"/api/v1/beds/{bed['id']}/status",
                    json={"status": "OCCUPIED"},
                    headers=h_a,
                )
                assert patch_res.status_code == 200

                ev_bed = ws_a.receive_json()
                assert ev_bed["type"] == "BED_UPDATED"
                assert ev_bed["source"] == "internal"
                assert ev_bed["payload"]["status"] == "OCCUPIED"

                ev_notif = ws_a.receive_json()
                assert ev_notif["type"] == "NOTIFICATION_CREATED"
                assert ev_notif["payload"]["severity"] == "CRITICAL"

                # Webhook externe (OpenMRS libère le lit) -> BED_UPDATED (external)
                raw_bed = fhir_server.get_raw("Location", bed["id"])
                assert raw_bed is not None
                raw_bed["meta"]["source"] = "urn:client:openmrs"
                raw_bed["operationalStatus"]["code"] = "U"
                wh_res = tc.put(
                    f"/api/v1/webhooks/fhir/Location/{bed['id']}",
                    json=raw_bed,
                    headers={"X-Webhook-Secret": settings.fhir_webhook_secret},
                )
                assert wh_res.status_code == 200

                ev_ext = ws_a.receive_json()
                assert ev_ext["type"] == "BED_UPDATED"
                assert ev_ext["source"] == "external"
                assert ev_ext["payload"]["status"] == "FREE"
    finally:
        mock_router.stop()

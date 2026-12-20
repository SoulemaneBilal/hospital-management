"""Tests unitaires RBAC, isolation multi-tenant (`get_tenant_id`), audit et bootstrap CLI."""

from collections.abc import AsyncGenerator

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantId
from app.cli.bootstrap import ensure_platform_admin
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.enums import Role
from app.core.security import create_access_token
from app.models import User
from tests.conftest import seed_user

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


def _auth_header(user: User, settings: Settings) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        organization_fhir_id=user.organization_fhir_id,
        settings=settings,
    )
    return {"Authorization": f"Bearer {token}"}


async def test_platform_admin_users_and_audit_cross_tenant(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    p_admin = await seed_user(
        db_session,
        email="platform@hms.org",
        password=TEST_PASS,
        role=Role.PLATFORM_ADMIN,
    )
    headers = _auth_header(p_admin, test_settings)

    # Création d'un HOSPITAL_ADMIN sur org-a et d'un autre sur org-b
    r1 = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "admin-a@hms.org",
            "password": TEST_PASS,
            "full_name": "Admin A",
            "role": "HOSPITAL_ADMIN",
            "organization_fhir_id": "org-a",
        },
    )
    assert r1.status_code == 201

    r2 = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "admin-b@hms.org",
            "password": TEST_PASS,
            "full_name": "Admin B",
            "role": "HOSPITAL_ADMIN",
            "organization_fhir_id": "org-b",
        },
    )
    assert r2.status_code == 201

    # Doublon email -> 409
    dup = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "admin-a@hms.org",
            "password": TEST_PASS,
            "full_name": "Dup",
            "role": "HOSPITAL_ADMIN",
            "organization_fhir_id": "org-a",
        },
    )
    assert dup.status_code == 409

    # Liste globale et filtrée
    all_users = await client.get("/api/v1/users", headers=headers)
    assert all_users.status_code == 200
    assert len(all_users.json()) == 3

    only_a = await client.get("/api/v1/users?organization_fhir_id=org-a", headers=headers)
    assert only_a.status_code == 200
    assert [u["email"] for u in only_a.json()] == ["admin-a@hms.org"]

    # Audit logs filtrables
    logs_all = await client.get("/api/v1/audit-logs", headers=headers)
    assert logs_all.status_code == 200
    assert len(logs_all.json()) == 2


async def test_hospital_admin_scoped_to_own_tenant_and_cannot_escalate(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    admin_a = await seed_user(
        db_session,
        email="admin-a@hms.org",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id="org-a",
    )
    staff_b = await seed_user(
        db_session,
        email="staff-b@hms.org",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-b",
    )
    headers_a = _auth_header(admin_a, test_settings)

    # Peut créer un STAFF_MANAGER dans son propre tenant
    ok_create = await client.post(
        "/api/v1/users",
        headers=headers_a,
        json={
            "email": "staff-a@hms.org",
            "password": TEST_PASS,
            "full_name": "Staff A",
            "role": "STAFF_MANAGER",
        },
    )
    assert ok_create.status_code == 201
    assert ok_create.json()["organization_fhir_id"] == "org-a"

    # Interdit de créer un PLATFORM_ADMIN -> 403
    escalate = await client.post(
        "/api/v1/users",
        headers=headers_a,
        json={
            "email": "hack@hms.org",
            "password": TEST_PASS,
            "full_name": "Hacker",
            "role": "PLATFORM_ADMIN",
        },
    )
    assert escalate.status_code == 403

    # Interdit de créer ou modifier sur org-b -> 403
    cross_create = await client.post(
        "/api/v1/users",
        headers=headers_a,
        json={
            "email": "other@hms.org",
            "password": TEST_PASS,
            "full_name": "Other",
            "role": "STAFF_MANAGER",
            "organization_fhir_id": "org-b",
        },
    )
    assert cross_create.status_code == 403

    cross_patch = await client.patch(
        f"/api/v1/users/{staff_b.id}",
        headers=headers_a,
        json={"is_active": False},
    )
    assert cross_patch.status_code == 403

    # Ne voit que les utilisateurs et logs d'audit de org-a
    listed = await client.get("/api/v1/users", headers=headers_a)
    assert listed.status_code == 200
    emails = {u["email"] for u in listed.json()}
    assert emails == {"admin-a@hms.org", "staff-a@hms.org"}

    logs = await client.get("/api/v1/audit-logs", headers=headers_a)
    assert logs.status_code == 200
    assert all(log["organization_fhir_id"] == "org-a" for log in logs.json())


async def test_staff_and_reader_forbidden_on_admin_endpoints(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    staff = await seed_user(
        db_session,
        email="staff@hms.org",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-a",
    )
    reader = await seed_user(
        db_session,
        email="reader@hms.org",
        password=TEST_PASS,
        role=Role.EXTERNAL_READER,
        organization_fhir_id="org-a",
    )

    for user in (staff, reader):
        headers = _auth_header(user, test_settings)
        assert (await client.get("/api/v1/users", headers=headers)).status_code == 403
        assert (await client.get("/api/v1/audit-logs", headers=headers)).status_code == 403


async def test_get_tenant_id_dependency_behavior(
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    mini_app = FastAPI()

    @mini_app.get("/tenant-check")
    async def _check(tenant_id: TenantId) -> dict[str, str]:
        return {"tenant_id": tenant_id}

    async def _override_db() -> AsyncGenerator[AsyncSession]:
        yield db_session

    mini_app.dependency_overrides[get_db] = _override_db
    mini_app.dependency_overrides[get_settings] = lambda: test_settings

    p_admin = await seed_user(
        db_session,
        email="pa@hms.org",
        password=TEST_PASS,
        role=Role.PLATFORM_ADMIN,
    )
    staff_a = await seed_user(
        db_session,
        email="sa@hms.org",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-a",
    )

    async with AsyncClient(
        transport=ASGITransport(app=mini_app),
        base_url="http://test",
    ) as ac:
        pa_headers = _auth_header(p_admin, test_settings)
        # PLATFORM_ADMIN sans header -> 400
        assert (await ac.get("/tenant-check", headers=pa_headers)).status_code == 400
        # PLATFORM_ADMIN avec X-Organization-Id -> 200
        ok_pa = await ac.get(
            "/tenant-check",
            headers={**pa_headers, "X-Organization-Id": "org-z"},
        )
        assert ok_pa.status_code == 200
        assert ok_pa.json() == {"tenant_id": "org-z"}

        # Utilisateur scopé sans header -> son org
        sa_headers = _auth_header(staff_a, test_settings)
        ok_sa = await ac.get("/tenant-check", headers=sa_headers)
        assert ok_sa.status_code == 200
        assert ok_sa.json() == {"tenant_id": "org-a"}

        # Utilisateur scopé qui tente de spoofer X-Organization-Id -> 403
        spoof = await ac.get(
            "/tenant-check",
            headers={**sa_headers, "X-Organization-Id": "org-b"},
        )
        assert spoof.status_code == 403


async def test_bootstrap_cli_idempotent(db_session: AsyncSession) -> None:
    user1, created1 = await ensure_platform_admin(
        db_session,
        email="root@hms.org",
        password=TEST_PASS,
        full_name="Root Admin",
    )
    assert created1 is True
    assert user1.role == Role.PLATFORM_ADMIN
    assert user1.organization_fhir_id is None

    user2, created2 = await ensure_platform_admin(
        db_session,
        email="root@hms.org",
        password=TEST_PASS,
        full_name="Root Admin",
    )
    assert created2 is False
    assert user2.id == user1.id

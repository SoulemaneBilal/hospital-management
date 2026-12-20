"""Tests unitaires pour les routes d'authentification JWT et Refresh Tokens."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import Role
from tests.conftest import seed_user

TEST_PASS = "CorrectPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_health_endpoint(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_login_success_and_me(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_user(
        db_session,
        email="admin@hopital-a.com",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id="org-a",
        full_name="Admin Hopital A",
    )

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@hopital-a.com", "password": TEST_PASS},
    )
    assert login_resp.status_code == 200
    data = login_resp.json()
    assert data["token_type"] == "bearer"  # noqa: S105
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["user"]["email"] == "admin@hopital-a.com"
    assert data["user"]["role"] == "HOSPITAL_ADMIN"
    assert data["user"]["organization_fhir_id"] == "org-a"

    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "admin@hopital-a.com"


async def test_login_wrong_password_and_inactive_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_user(
        db_session,
        email="active@hopital.com",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-1",
    )
    await seed_user(
        db_session,
        email="inactive@hopital.com",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-1",
        is_active=False,
    )

    bad_pw = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "active@hopital.com",
            "password": "wrong-password",  # pragma: allowlist secret
        },
    )
    assert bad_pw.status_code == 401

    inactive = await client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@hopital.com", "password": TEST_PASS},
    )
    assert inactive.status_code == 401


async def test_me_requires_valid_token(client: AsyncClient) -> None:
    missing = await client.get("/api/v1/auth/me")
    assert missing.status_code == 401

    invalid = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert invalid.status_code == 401


async def test_refresh_token_rotation_and_reuse_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_user(
        db_session,
        email="staff@hopital.com",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-1",
    )

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "staff@hopital.com", "password": TEST_PASS},
    )
    first_refresh = login_resp.json()["refresh_token"]

    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert refresh_resp.status_code == 200
    second_refresh = refresh_resp.json()["refresh_token"]
    assert second_refresh != first_refresh

    # Réutilisation de l'ancien refresh token révoqué -> 401
    reuse_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert reuse_resp.status_code == 401


async def test_logout_revokes_refresh_token(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_user(
        db_session,
        email="reader@hopital.com",
        password=TEST_PASS,
        role=Role.EXTERNAL_READER,
        organization_fhir_id="org-1",
    )

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "reader@hopital.com", "password": TEST_PASS},
    )
    refresh_token = login_resp.json()["refresh_token"]

    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
    )
    assert logout_resp.status_code == 204

    after_logout = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert after_logout.status_code == 401

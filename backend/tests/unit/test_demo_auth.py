"""Tests unitaires du mode démo 1-clic et du script idempotent `seed_demo`."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.cli.seed_demo import seed_demo_environment
from app.core.config import Settings
from app.core.enums import Role
from app.fhir.client import FhirClient
from app.fhir.gateway import FhirGateway
from tests.conftest import seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_demo_endpoints_disabled_when_demo_mode_false(
    client: AsyncClient,
    test_settings: Settings,
) -> None:
    assert test_settings.demo_mode is False

    accounts = await client.get("/api/v1/auth/demo-accounts")
    assert accounts.status_code == 200
    assert accounts.json() == []

    login_resp = await client.post(
        "/api/v1/auth/demo-login",
        json={"email": "platform.admin@demo-hms.org"},
    )
    assert login_resp.status_code == 403


async def test_seed_demo_idempotent_and_demo_login_flow(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    test_settings.demo_mode = True
    _ = fhir_server

    import httpx

    async with httpx.AsyncClient() as http_client:
        gateway = FhirGateway(
            FhirClient(
                http_client=http_client,
                base_url=test_settings.fhir_base_url,
                source_urn=test_settings.fhir_source_urn,
            )
        )
        orgs_1 = await seed_demo_environment(db_session, gateway)
        orgs_2 = await seed_demo_environment(db_session, gateway)

        assert orgs_1 == orgs_2
        assert len(await gateway.list_organizations()) == 2
        assert len(await gateway.list_wards(orgs_1["fann"])) == 3
        assert len(await gateway.list_beds(orgs_1["fann"])) == 10
        assert len(await gateway.list_oxygen(orgs_1["fann"])) == 5
        assert len(await gateway.list_blood(orgs_1["fann"])) == 5
        assert len(await gateway.list_reservations(orgs_1["fann"])) == 1

    # 1. Liste des 5 comptes démo dans l'ordre canonique
    accounts_resp = await client.get("/api/v1/auth/demo-accounts")
    assert accounts_resp.status_code == 200
    accounts = accounts_resp.json()
    assert len(accounts) == 5
    assert accounts[0]["email"] == "platform.admin@demo-hms.org"
    assert accounts[0]["role"] == "PLATFORM_ADMIN"
    assert accounts[1]["organization_fhir_id"] == orgs_1["fann"]
    assert accounts[4]["organization_fhir_id"] == orgs_1["thies"]

    # 2. Connexion en 1 clic sur un compte démo -> vrai JWT + /me + alertes non lues présentes
    demo_login = await client.post(
        "/api/v1/auth/demo-login",
        json={"email": "cadre.fann@demo-hms.org"},
    )
    assert demo_login.status_code == 200
    token = demo_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "cadre.fann@demo-hms.org"

    summary = await client.get("/api/v1/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["beds"]["total"] == 10
    assert summary.json()["unread_notifications"] >= 1

    # 3. Un compte non-démo est refusé en 403 même en DEMO_MODE=true
    await seed_user(
        db_session,
        email="regular@hopital.com",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id=orgs_1["fann"],
    )
    forbidden = await client.post(
        "/api/v1/auth/demo-login",
        json={"email": "regular@hopital.com"},
    )
    assert forbidden.status_code == 403

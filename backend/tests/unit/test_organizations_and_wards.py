"""Tests unitaires pour `/api/v1/organizations` et `/api/v1/wards`."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import Role
from tests.conftest import auth_headers_for, seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_organizations_rbac_and_audit(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    platform_admin = await seed_user(
        db_session,
        email="root@hms.local",
        password=TEST_PASS,
        role=Role.PLATFORM_ADMIN,
    )
    admin_headers = auth_headers_for(platform_admin, test_settings)

    create_1 = await client.post(
        "/api/v1/organizations",
        json={"name": "CHU Nord", "city": "Dakar"},
        headers=admin_headers,
    )
    assert create_1.status_code == 201
    org_1_id = create_1.json()["id"]

    create_2 = await client.post(
        "/api/v1/organizations",
        json={"name": "Clinique Sud", "city": "Thiès"},
        headers=admin_headers,
    )
    assert create_2.status_code == 201
    org_2_id = create_2.json()["id"]

    # Vérifie que meta.source anti-boucle est bien écrit dans HAPI FHIR
    raw_org = fhir_server.get_raw("Organization", org_1_id)
    assert raw_org is not None
    assert raw_org["meta"]["source"] == test_settings.fhir_source_urn

    hospital_admin = await seed_user(
        db_session,
        email="admin@nord.local",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id=org_1_id,
    )
    hosp_headers = auth_headers_for(hospital_admin, test_settings)

    # Un HOSPITAL_ADMIN ne peut pas créer une Organization ni lire celle d'un autre tenant
    forbidden_create = await client.post(
        "/api/v1/organizations",
        json={"name": "Autre"},
        headers=hosp_headers,
    )
    assert forbidden_create.status_code == 403

    own_list = await client.get("/api/v1/organizations", headers=hosp_headers)
    assert own_list.status_code == 200
    assert [o["id"] for o in own_list.json()] == [org_1_id]

    cross_read = await client.get(f"/api/v1/organizations/{org_2_id}", headers=hosp_headers)
    assert cross_read.status_code == 403


async def test_wards_crud_and_delete_conflict_with_attached_bed(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    _ = fhir_server
    admin = await seed_user(
        db_session,
        email="admin@org1.local",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id="org-1",
    )
    headers = auth_headers_for(admin, test_settings)

    create_ward = await client.post(
        "/api/v1/wards",
        json={"name": "Urgences", "description": "Rez-de-chaussée"},
        headers=headers,
    )
    assert create_ward.status_code == 201
    ward_id = create_ward.json()["id"]

    # Attacher un lit à ce service
    create_bed = await client.post(
        "/api/v1/beds",
        json={"name": "Lit U-01", "ward_id": ward_id},
        headers=headers,
    )
    assert create_bed.status_code == 201
    bed_id = create_bed.json()["id"]

    # Suppression refusée tant qu'un lit est rattaché
    conflict_del = await client.delete(f"/api/v1/wards/{ward_id}", headers=headers)
    assert conflict_del.status_code == 409

    # Après suppression du lit, la suppression du service passe
    assert (await client.delete(f"/api/v1/beds/{bed_id}", headers=headers)).status_code == 204
    assert (await client.delete(f"/api/v1/wards/{ward_id}", headers=headers)).status_code == 204

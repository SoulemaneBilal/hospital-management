"""Tests unitaires pour `/api/v1/oxygen` et `/api/v1/blood`."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import Role
from tests.conftest import auth_headers_for, seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_oxygen_crud_status_and_tenant_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    admin_a = await seed_user(
        db_session,
        email="admin@a.local",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id="org-a",
    )
    staff_a = await seed_user(
        db_session,
        email="staff@a.local",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-a",
    )
    admin_b = await seed_user(
        db_session,
        email="admin@b.local",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id="org-b",
    )

    h_admin_a = auth_headers_for(admin_a, test_settings)
    h_staff_a = auth_headers_for(staff_a, test_settings)
    h_admin_b = auth_headers_for(admin_b, test_settings)

    ward = (await client.post("/api/v1/wards", json={"name": "Bloc Op"}, headers=h_admin_a)).json()

    created = await client.post(
        "/api/v1/oxygen",
        json={
            "name": "Bouteille O2 #7",
            "device_type": "CYLINDER",
            "serial_number": "O2-007",
            "ward_id": ward["id"],
            "level_percent": 90,
        },
        headers=h_admin_a,
    )
    assert created.status_code == 201
    dev_id = created.json()["id"]
    assert created.json()["ward_name"] == "Bloc Op"
    assert created.json()["level_percent"] == 90

    # Mise à jour rapide du statut et du niveau par STAFF_MANAGER
    patched = await client.patch(
        f"/api/v1/oxygen/{dev_id}/status",
        json={"status": "IN_USE", "level_percent": 45},
        headers=h_staff_a,
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "IN_USE"
    assert patched.json()["level_percent"] == 45

    raw_dev = fhir_server.get_raw("Device", dev_id)
    assert raw_dev is not None
    assert raw_dev["owner"]["reference"] == "Organization/org-a"
    assert raw_dev["meta"]["source"] == test_settings.fhir_source_urn

    # Cross-tenant bloqué en 404
    assert (await client.get(f"/api/v1/oxygen/{dev_id}", headers=h_admin_b)).status_code == 404

    # Filtre par type & statut
    filtered = await client.get(
        "/api/v1/oxygen?device_type=CYLINDER&status=IN_USE",
        headers=h_staff_a,
    )
    assert [item["id"] for item in filtered.json()] == [dev_id]


async def test_blood_crud_filters_rbac_and_tenant_tag_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    staff_a = await seed_user(
        db_session,
        email="staff@a.local",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-a",
    )
    reader_a = await seed_user(
        db_session,
        email="reader@a.local",
        password=TEST_PASS,
        role=Role.EXTERNAL_READER,
        organization_fhir_id="org-a",
    )
    staff_b = await seed_user(
        db_session,
        email="staff@b.local",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-b",
    )

    h_staff_a = auth_headers_for(staff_a, test_settings)
    h_reader_a = auth_headers_for(reader_a, test_settings)
    h_staff_b = auth_headers_for(staff_b, test_settings)

    # EXTERNAL_READER ne peut pas créer de produit sanguin
    assert (
        await client.post(
            "/api/v1/blood",
            json={"blood_group": "O-", "quantity": 2},
            headers=h_reader_a,
        )
    ).status_code == 403

    created_a = await client.post(
        "/api/v1/blood",
        json={
            "blood_group": "O-",
            "component": "PACKED_RED_CELLS",
            "quantity": 4,
            "lot_number": "CGR-2026-01",
            "expiration_date": "2027-03-01",
        },
        headers=h_staff_a,
    )
    assert created_a.status_code == 201
    prod_a_id = created_a.json()["id"]

    created_b = await client.post(
        "/api/v1/blood",
        json={"blood_group": "O-", "quantity": 5},
        headers=h_staff_b,
    )
    assert created_b.status_code == 201
    prod_b_id = created_b.json()["id"]

    # Vérifie le tag tenant dans HAPI FHIR
    raw_a = fhir_server.get_raw("BiologicallyDerivedProduct", prod_a_id)
    assert raw_a is not None
    assert {"system": "urn:hms:tenant", "code": "Organization/org-a"} in raw_a["meta"]["tag"]

    # Lecture filtrée org-a ne voit pas le lot org-b
    listed_a = await client.get("/api/v1/blood?blood_group=O-", headers=h_reader_a)
    assert [p["id"] for p in listed_a.json()] == [prod_a_id]

    # Accès direct au lot org-b depuis org-a -> 404
    assert (await client.get(f"/api/v1/blood/{prod_b_id}", headers=h_staff_a)).status_code == 404

    # Mise à jour de statut/quantité
    patched = await client.patch(
        f"/api/v1/blood/{prod_a_id}/status",
        json={"status": "DISTRIBUTED", "quantity": 0},
        headers=h_staff_a,
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "DISTRIBUTED"
    assert patched.json()["quantity"] == 0

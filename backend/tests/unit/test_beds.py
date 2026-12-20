"""Tests unitaires pour `/api/v1/beds` (filtrage R4 backend, statut 1-clic, RBAC, tenant)."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import Role
from tests.conftest import auth_headers_for, seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_beds_filtering_status_rbac_and_cross_tenant_isolation(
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
    reader_a = await seed_user(
        db_session,
        email="reader@a.local",
        password=TEST_PASS,
        role=Role.EXTERNAL_READER,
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
    h_reader_a = auth_headers_for(reader_a, test_settings)
    h_admin_b = auth_headers_for(admin_b, test_settings)

    ward_a = (
        await client.post("/api/v1/wards", json={"name": "Réanimation"}, headers=h_admin_a)
    ).json()
    ward_b = (
        await client.post("/api/v1/wards", json={"name": "Pédiatrie"}, headers=h_admin_b)
    ).json()

    bed_a1 = (
        await client.post(
            "/api/v1/beds",
            json={"name": "Lit R1", "ward_id": ward_a["id"], "room_number": "101"},
            headers=h_admin_a,
        )
    ).json()
    bed_a2 = (
        await client.post(
            "/api/v1/beds",
            json={"name": "Lit R2", "ward_id": ward_a["id"], "status": "OCCUPIED"},
            headers=h_admin_a,
        )
    ).json()
    bed_b1 = (
        await client.post(
            "/api/v1/beds",
            json={"name": "Lit P1", "ward_id": ward_b["id"]},
            headers=h_admin_b,
        )
    ).json()

    # Liste des lits org-a : ne retourne pas le service (wa) ni le lit org-b
    list_all_a = await client.get("/api/v1/beds", headers=h_reader_a)
    assert list_all_a.status_code == 200
    assert {b["id"] for b in list_all_a.json()} == {bed_a1["id"], bed_a2["id"]}
    assert "resourceType" not in list_all_a.json()[0]

    # Filtrage par statut
    list_free = await client.get("/api/v1/beds?status=FREE", headers=h_reader_a)
    assert [b["id"] for b in list_free.json()] == [bed_a1["id"]]

    # EXTERNAL_READER bloqué en 403 sur le changement de statut
    forbidden_patch = await client.patch(
        f"/api/v1/beds/{bed_a1['id']}/status",
        json={"status": "CLEANING"},
        headers=h_reader_a,
    )
    assert forbidden_patch.status_code == 403

    # STAFF_MANAGER autorisé sur le changement de statut en 1 clic
    ok_patch = await client.patch(
        f"/api/v1/beds/{bed_a1['id']}/status",
        json={"status": "CLEANING"},
        headers=h_staff_a,
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["status"] == "CLEANING"

    # Vérifie que HAPI FHIR a reçu `operationalStatus.code == "H"` et `meta.source`
    raw_bed = fhir_server.get_raw("Location", bed_a1["id"])
    assert raw_bed is not None
    assert raw_bed["operationalStatus"]["code"] == "H"
    assert raw_bed["meta"]["source"] == test_settings.fhir_source_urn

    # Isolation cross-tenant : admin_a reçoit 404 sur bed_b1
    cross_get = await client.get(f"/api/v1/beds/{bed_b1['id']}", headers=h_admin_a)
    assert cross_get.status_code == 404

    # Vérifie l'audit log PostgreSQL
    audits = await client.get("/api/v1/audit-logs?resource_type=BED", headers=h_admin_a)
    assert audits.status_code == 200
    actions = {entry["action"] for entry in audits.json()}
    assert {"BED_CREATED", "BED_STATUS_UPDATED"}.issubset(actions)

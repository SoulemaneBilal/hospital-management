"""Tests unitaires pour `/api/v1/reservations` (cycle de vie complet lit et sang)."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import Role
from tests.conftest import auth_headers_for, seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_bed_reservation_cancel_and_fulfill_lifecycle(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    admin = await seed_user(
        db_session,
        email="admin@org1.local",
        password=TEST_PASS,
        role=Role.HOSPITAL_ADMIN,
        organization_fhir_id="org-1",
    )
    staff = await seed_user(
        db_session,
        email="staff@org1.local",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-1",
    )
    h_admin = auth_headers_for(admin, test_settings)
    h_staff = auth_headers_for(staff, test_settings)

    ward = (await client.post("/api/v1/wards", json={"name": "Cardio"}, headers=h_admin)).json()
    bed = (
        await client.post(
            "/api/v1/beds",
            json={"name": "Lit C-01", "ward_id": ward["id"]},
            headers=h_admin,
        )
    ).json()

    # 1. Réservation du lit -> passe à RESERVED
    res_1 = await client.post(
        "/api/v1/reservations",
        json={
            "resource_type": "BED",
            "target_fhir_id": bed["id"],
            "quantity": 1,
            "reserved_for": "Patient Transfert #1",
        },
        headers=h_staff,
    )
    assert res_1.status_code == 201
    res_1_id = res_1.json()["id"]
    assert (await client.get(f"/api/v1/beds/{bed['id']}", headers=h_staff)).json()[
        "status"
    ] == "RESERVED"

    # 2. Double réservation refusée (409)
    conflict = await client.post(
        "/api/v1/reservations",
        json={
            "resource_type": "BED",
            "target_fhir_id": bed["id"],
            "quantity": 1,
            "reserved_for": "Patient #2",
        },
        headers=h_staff,
    )
    assert conflict.status_code == 409

    # 3. Annulation -> le lit redevient FREE
    cancelled = await client.post(f"/api/v1/reservations/{res_1_id}/cancel", headers=h_staff)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert (await client.get(f"/api/v1/beds/{bed['id']}", headers=h_staff)).json()[
        "status"
    ] == "FREE"

    # 4. Nouvelle réservation puis confirmation -> OCCUPIED + SupplyDelivery créé
    res_2 = await client.post(
        "/api/v1/reservations",
        json={
            "resource_type": "BED",
            "target_fhir_id": bed["id"],
            "quantity": 1,
            "reserved_for": "Patient #3",
        },
        headers=h_staff,
    )
    res_2_id = res_2.json()["id"]
    fulfilled = await client.post(f"/api/v1/reservations/{res_2_id}/fulfill", headers=h_staff)
    assert fulfilled.status_code == 200
    assert fulfilled.json()["status"] == "FULFILLED"
    assert (await client.get(f"/api/v1/beds/{bed['id']}", headers=h_staff)).json()[
        "status"
    ] == "OCCUPIED"

    deliveries = fhir_server.list_raw("SupplyDelivery")
    assert len(deliveries) == 1
    assert deliveries[0]["basedOn"][0]["reference"] == f"SupplyRequest/{res_2_id}"


async def test_blood_reservation_partial_lot_and_full_bag(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    _ = fhir_server
    staff = await seed_user(
        db_session,
        email="staff@org1.local",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-1",
    )
    headers = auth_headers_for(staff, test_settings)

    # Cas A : lot partiel (5 poches, réservation de 2 puis annulation -> retour à 5)
    lot = (
        await client.post(
            "/api/v1/blood",
            json={"blood_group": "A+", "quantity": 5},
            headers=headers,
        )
    ).json()
    res_partial = await client.post(
        "/api/v1/reservations",
        json={
            "resource_type": "BLOOD",
            "target_fhir_id": lot["id"],
            "quantity": 2,
            "reserved_for": "Bloc Chirurgie",
        },
        headers=headers,
    )
    assert res_partial.status_code == 201
    lot_after_res = (await client.get(f"/api/v1/blood/{lot['id']}", headers=headers)).json()
    assert lot_after_res["quantity"] == 3
    assert lot_after_res["status"] == "AVAILABLE"

    await client.post(f"/api/v1/reservations/{res_partial.json()['id']}/cancel", headers=headers)
    lot_after_cancel = (await client.get(f"/api/v1/blood/{lot['id']}", headers=headers)).json()
    assert lot_after_cancel["quantity"] == 5
    assert lot_after_cancel["status"] == "AVAILABLE"

    # Cas B : poche unitaire (1/1 -> RESERVED -> fulfill -> DISTRIBUTED & quantity 0)
    bag = (
        await client.post(
            "/api/v1/blood",
            json={"blood_group": "O-", "quantity": 1},
            headers=headers,
        )
    ).json()
    res_bag = await client.post(
        "/api/v1/reservations",
        json={
            "resource_type": "BLOOD",
            "target_fhir_id": bag["id"],
            "quantity": 1,
            "reserved_for": "Urgences",
        },
        headers=headers,
    )
    assert res_bag.status_code == 201
    assert (await client.get(f"/api/v1/blood/{bag['id']}", headers=headers)).json()[
        "status"
    ] == "RESERVED"

    await client.post(f"/api/v1/reservations/{res_bag.json()['id']}/fulfill", headers=headers)
    bag_after = (await client.get(f"/api/v1/blood/{bag['id']}", headers=headers)).json()
    assert bag_after["status"] == "DISTRIBUTED"
    assert bag_after["quantity"] == 0

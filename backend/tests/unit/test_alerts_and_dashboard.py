"""Tests unitaires des règles d'alerte, notifications in-app et synthèse dashboard."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import Role
from tests.conftest import auth_headers_for, seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


async def test_alert_rules_validation_rbac_triggering_and_deduplication(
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
    staff = await seed_user(
        db_session,
        email="staff@org1.local",
        password=TEST_PASS,
        role=Role.STAFF_MANAGER,
        organization_fhir_id="org-1",
    )
    h_admin = auth_headers_for(admin, test_settings)
    h_staff = auth_headers_for(staff, test_settings)

    # STAFF_MANAGER ne peut pas créer une règle d'alerte
    forbidden = await client.post(
        "/api/v1/alert-rules",
        json={"resource_type": "BLOOD", "min_available": 3},
        headers=h_staff,
    )
    assert forbidden.status_code == 403

    # Validation d'une combinaison filter_key / resource_type invalide -> 422
    invalid = await client.post(
        "/api/v1/alert-rules",
        json={
            "resource_type": "BED",
            "filter_key": "blood_group",
            "filter_value": "O-",
            "min_available": 2,
        },
        headers=h_admin,
    )
    assert invalid.status_code == 422

    # Règle critique sur le sang O- (seuil minimum = 3 unités)
    rule_resp = await client.post(
        "/api/v1/alert-rules",
        json={
            "resource_type": "BLOOD",
            "filter_key": "blood_group",
            "filter_value": "O-",
            "min_available": 3,
            "severity": "CRITICAL",
        },
        headers=h_admin,
    )
    assert rule_resp.status_code == 201
    rule_id = rule_resp.json()["id"]

    # Stock initial de 4 poches O- (>= 3 -> aucune notification)
    bag = (
        await client.post(
            "/api/v1/blood",
            json={"blood_group": "O-", "quantity": 4},
            headers=h_staff,
        )
    ).json()
    assert (await client.get("/api/v1/notifications", headers=h_staff)).json() == []

    # Stock passe à 2 (< 3) -> 1 notification CRITICAL créée
    await client.patch(
        f"/api/v1/blood/{bag['id']}/status",
        json={"status": "AVAILABLE", "quantity": 2},
        headers=h_staff,
    )
    notifs = (await client.get("/api/v1/notifications?unread_only=true", headers=h_staff)).json()
    assert len(notifs) == 1
    assert notifs[0]["severity"] == "CRITICAL"
    assert notifs[0]["alert_rule_id"] == rule_id
    notif_1_id = notifs[0]["id"]

    # Nouvelle baisse à 1 tant que la notification est non lue -> déduplication anti-spam
    await client.patch(
        f"/api/v1/blood/{bag['id']}/status",
        json={"status": "AVAILABLE", "quantity": 1},
        headers=h_staff,
    )
    notifs_after = (
        await client.get("/api/v1/notifications?unread_only=true", headers=h_staff)
    ).json()
    assert len(notifs_after) == 1

    # Acquittement de la notification puis nouvelle baisse à 0 -> nouvelle alerte créée
    ack = await client.patch(f"/api/v1/notifications/{notif_1_id}/read", headers=h_staff)
    assert ack.status_code == 200
    assert ack.json()["is_read"] is True
    assert ack.json()["acknowledged_by_user_id"] == str(staff.id)

    await client.patch(
        f"/api/v1/blood/{bag['id']}/status",
        json={"status": "DISTRIBUTED", "quantity": 0},
        headers=h_staff,
    )
    unread_now = (
        await client.get("/api/v1/notifications?unread_only=true", headers=h_staff)
    ).json()
    assert len(unread_now) == 1
    assert unread_now[0]["id"] != notif_1_id

    # read-all acquitte tout
    read_all = await client.post("/api/v1/notifications/read-all", headers=h_staff)
    assert read_all.status_code == 200
    assert read_all.json()["updated"] == 1
    assert (
        await client.get("/api/v1/notifications?unread_only=true", headers=h_staff)
    ).json() == []

    # Mise à jour et suppression de la règle
    patch_rule = await client.patch(
        f"/api/v1/alert-rules/{rule_id}",
        json={"min_available": 5, "is_active": False},
        headers=h_admin,
    )
    assert patch_rule.status_code == 200
    assert patch_rule.json()["min_available"] == 5
    assert patch_rule.json()["is_active"] is False

    del_rule = await client.delete(f"/api/v1/alert-rules/{rule_id}", headers=h_admin)
    assert del_rule.status_code == 204


async def test_dashboard_summary_global_and_by_ward(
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

    ward_1 = (await client.post("/api/v1/wards", json={"name": "Réa"}, headers=headers)).json()
    ward_2 = (await client.post("/api/v1/wards", json={"name": "Urg"}, headers=headers)).json()

    await client.post(
        "/api/v1/beds",
        json={"name": "L1", "ward_id": ward_1["id"], "status": "FREE"},
        headers=headers,
    )
    bed_2 = (
        await client.post(
            "/api/v1/beds",
            json={"name": "L2", "ward_id": ward_2["id"], "status": "FREE"},
            headers=headers,
        )
    ).json()
    await client.post(
        "/api/v1/oxygen",
        json={"name": "O2-1", "device_type": "VENTILATOR", "ward_id": ward_1["id"]},
        headers=headers,
    )
    await client.post(
        "/api/v1/blood",
        json={"blood_group": "O-", "quantity": 3},
        headers=headers,
    )
    await client.post(
        "/api/v1/reservations",
        json={
            "resource_type": "BED",
            "target_fhir_id": bed_2["id"],
            "quantity": 1,
            "reserved_for": "Patient X",
        },
        headers=headers,
    )

    summary_all = (await client.get("/api/v1/dashboard/summary", headers=headers)).json()
    assert summary_all["beds"]["total"] == 2
    assert summary_all["beds"]["by_status"]["FREE"] == 1
    assert summary_all["beds"]["by_status"]["RESERVED"] == 1
    assert summary_all["oxygen"]["total"] == 1
    assert summary_all["oxygen"]["by_type"]["VENTILATOR"] == 1
    assert summary_all["blood"]["available_units"] == 3
    assert summary_all["blood"]["available_by_group"]["O-"] == 3
    assert summary_all["active_reservations"] == 1

    summary_w1 = (
        await client.get(f"/api/v1/dashboard/summary?ward_id={ward_1['id']}", headers=headers)
    ).json()
    assert summary_w1["beds"]["total"] == 1
    assert summary_w1["oxygen"]["total"] == 1

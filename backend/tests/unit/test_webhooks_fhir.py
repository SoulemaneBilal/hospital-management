"""Tests unitaires du webhook interne HAPI FHIR (`/api/v1/webhooks/fhir`) et anti-boucle."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import Role
from tests.conftest import auth_headers_for, seed_user
from tests.fhir_mock import InMemoryFhirServer

TEST_PASS = "StrongPass123!"  # pragma: allowlist secret  # noqa: S105


def _bed_fhir_payload(
    *,
    bed_id: str,
    org_id: str,
    op_code: str,
    source: str | None,
    physical_code: str = "bd",
) -> dict[str, object]:
    meta: dict[str, object] = {}
    if source is not None:
        meta["source"] = source
    return {
        "resourceType": "Location",
        "id": bed_id,
        "meta": meta,
        "status": "active",
        "mode": "instance",
        "name": f"Lit {bed_id}",
        "physicalType": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/location-physical-type",
                    "code": physical_code,
                }
            ]
        },
        "operationalStatus": {
            "system": "http://terminology.hl7.org/CodeSystem/v2-0116",
            "code": op_code,
        },
        "managingOrganization": {"reference": f"Organization/{org_id}"},
    }


async def test_webhook_secret_verification_and_anti_loop(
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
    h_admin = auth_headers_for(admin, test_settings)

    # Crée une règle d'alerte lits (min_available=1)
    await client.post(
        "/api/v1/alert-rules",
        json={"resource_type": "BED", "min_available": 1, "severity": "CRITICAL"},
        headers=h_admin,
    )

    bed_self = _bed_fhir_payload(
        bed_id="bed-self",
        org_id="org-1",
        op_code="O",
        source=test_settings.fhir_source_urn,
    )

    # 1. Secret manquant ou invalide -> 401
    assert (await client.post("/api/v1/webhooks/fhir", json=bed_self)).status_code == 401
    assert (
        await client.post(
            "/api/v1/webhooks/fhir",
            json=bed_self,
            headers={"X-Webhook-Secret": "bad-secret"},  # pragma: allowlist secret
        )
    ).status_code == 401

    # 2. Anti-boucle : meta.source == urn:app:clinical-manager -> ignoré, aucune alerte créée
    ignored = await client.post(
        "/api/v1/webhooks/fhir",
        json=bed_self,
        headers={"X-Webhook-Secret": test_settings.fhir_webhook_secret},
    )
    assert ignored.status_code == 200
    assert ignored.json()["status"] == "ignored"
    assert ignored.json()["reason"] == "self_origin"
    assert (await client.get("/api/v1/notifications", headers=h_admin)).json() == []


async def test_webhook_external_put_post_bundle_and_delete(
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
    h_admin = auth_headers_for(admin, test_settings)
    wh_headers = {"X-Webhook-Secret": test_settings.fhir_webhook_secret}

    await client.post(
        "/api/v1/alert-rules",
        json={"resource_type": "BED", "min_available": 1, "severity": "CRITICAL"},
        headers=h_admin,
    )

    # Simule un lit occupé par un SIH externe (OpenMRS) dans HAPI FHIR
    bed_ext = _bed_fhir_payload(
        bed_id="bed-ext-1",
        org_id="org-1",
        op_code="O",
        source="urn:client:openmrs",
    )
    fhir_server.seed(bed_ext)

    # 1. PUT rest-hook natif HAPI FHIR R4 -> traité + déclenche l'alerte de seuil
    put_resp = await client.put(
        "/api/v1/webhooks/fhir/Location/bed-ext-1",
        json=bed_ext,
        headers=wh_headers,
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["status"] == "processed"
    assert put_resp.json()["processed"] == 1

    notifs = (await client.get("/api/v1/notifications", headers=h_admin)).json()
    assert len(notifs) == 1
    assert notifs[0]["severity"] == "CRITICAL"

    # 2. Location non-lit / non-service (chambre physicalType=ro) ignorée proprement
    room_payload = _bed_fhir_payload(
        bed_id="room-1",
        org_id="org-1",
        op_code="U",
        source="urn:client:openmrs",
        physical_code="ro",
    )
    room_resp = await client.post("/api/v1/webhooks/fhir", json=room_payload, headers=wh_headers)
    assert room_resp.status_code == 200
    assert room_resp.json()["status"] == "ignored"
    assert room_resp.json()["reason"] == "non_ward_or_bed_location"

    # 3. Bundle mixte (1 interne ignoré + 1 externe traité)
    bundle = {
        "resourceType": "Bundle",
        "type": "transaction",
        "entry": [
            {
                "resource": _bed_fhir_payload(
                    bed_id="b-self",
                    org_id="org-1",
                    op_code="U",
                    source=test_settings.fhir_source_urn,
                )
            },
            {"resource": bed_ext},
        ],
    }
    bundle_resp = await client.post("/api/v1/webhooks/fhir", json=bundle, headers=wh_headers)
    assert bundle_resp.status_code == 200
    assert bundle_resp.json()["processed"] == 1
    assert bundle_resp.json()["ignored"] == 1

    # 4. DELETE rest-hook
    del_resp = await client.delete(
        "/api/v1/webhooks/fhir/Device/dev-1?organization_id=org-1",
        headers=wh_headers,
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "acknowledged"
    assert del_resp.json()["processed"] == 1

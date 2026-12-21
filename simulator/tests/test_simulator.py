"""Tests unitaires du client OpenMRS (OpenHIM) et du récepteur d'événements sortants."""

import json

import httpx
import respx
from httpx import ASGITransport, AsyncClient

from sim.config import SimulatorSettings
from sim.openmrs_client import OpenMrsClient
from sim.receiver import create_receiver_app


async def test_openmrs_client_lists_beds_and_updates_status_via_openhim() -> None:
    router_url = "http://openhim.test:5001"
    bed_resource = {
        "resourceType": "Location",
        "id": "bed-42",
        "name": "Lit Réa-01",
        "physicalType": {"coding": [{"code": "bd"}]},
        "operationalStatus": {"code": "O"},
        "partOf": {"reference": "Location/ward-1", "display": "Réanimation"},
        "meta": {
            "source": "urn:app:clinical-manager",
            "tag": [{"system": "urn:hms:bed-status", "code": "RESERVED"}],
        },
    }
    ward_resource = {
        "resourceType": "Location",
        "id": "ward-1",
        "name": "Réanimation",
        "physicalType": {"coding": [{"code": "wa"}]},
    }
    captured_put: dict[str, object] = {}

    def _handle_put(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization", "").startswith("Basic ")
        body = json.loads(request.content)
        captured_put.update(body)
        return httpx.Response(200, json=body)

    with respx.mock(assert_all_called=False) as mock_router:
        mock_router.get(f"{router_url}/fhir/Location").mock(
            return_value=httpx.Response(
                200,
                json={
                    "resourceType": "Bundle",
                    "entry": [{"resource": ward_resource}, {"resource": bed_resource}],
                },
            )
        )
        mock_router.get(f"{router_url}/fhir/Location/bed-42").mock(
            return_value=httpx.Response(200, json=bed_resource)
        )
        mock_router.put(f"{router_url}/fhir/Location/bed-42").mock(side_effect=_handle_put)

        async with httpx.AsyncClient() as http:
            client = OpenMrsClient(
                http,
                router_url=router_url,
                client_id="external-ehr",
                client_password="secret",  # pragma: allowlist secret  # noqa: S106
            )
            beds = await client.list_beds("1001")
            assert len(beds) == 1
            assert beds[0]["id"] == "bed-42"
            assert beds[0]["status"] == "OCCUPIED"

            updated = await client.set_bed_status("bed-42", "FREE")
            assert updated["operationalStatus"]["code"] == "U"
            assert updated["meta"]["source"] == "urn:client:openmrs-simulator"
            assert "tag" not in updated["meta"]
            assert captured_put["id"] == "bed-42"


async def test_receiver_records_hms_events_and_ignores_self_origin() -> None:
    cfg = SimulatorSettings(simulator_source_urn="urn:client:openmrs-simulator")
    app = create_receiver_app(cfg)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://sim") as ac:
        assert (await ac.get("/health")).status_code == 200

        # Écho de sa propre écriture -> ignoré (anti-boucle)
        ignored = await ac.put(
            "/outbound/fhir/Location/bed-42",
            json={
                "resourceType": "Location",
                "id": "bed-42",
                "meta": {"source": "urn:client:openmrs-simulator"},
            },
        )
        assert ignored.status_code == 200
        assert ignored.json()["status"] == "ignored"
        assert (await ac.get("/events")).json() == []

        # Modification provenant de HMS -> enregistrée
        received = await ac.put(
            "/outbound/fhir/Location/bed-42",
            json={
                "resourceType": "Location",
                "id": "bed-42",
                "name": "Lit Réa-01",
                "operationalStatus": {"code": "O"},
                "meta": {"source": "urn:app:clinical-manager"},
            },
        )
        assert received.status_code == 200
        assert received.json()["status"] == "received"

        events = (await ac.get("/events")).json()
        assert len(events) == 1
        assert events[0]["resource_id"] == "bed-42"
        assert events[0]["source"] == "urn:app:clinical-manager"

        cleared = await ac.delete("/events")
        assert cleared.json()["cleared"] == 1
        assert (await ac.get("/events")).json() == []

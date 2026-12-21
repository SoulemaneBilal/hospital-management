"""Tests unitaires du provisioning OpenHIM et des Subscriptions HAPI FHIR."""

import hashlib
import json
from typing import Any

import httpx
import respx

from app.cli.setup_interop import (
    build_openhim_metadata,
    hash_openhim_client_password,
    provision_hapi_subscriptions,
    provision_openhim,
)
from app.core.config import Settings
from app.fhir.client import FhirClient
from app.fhir.gateway import FhirGateway
from tests.fhir_mock import InMemoryFhirServer


def test_openhim_client_hash_matches_basic_authentication_order() -> None:
    salt, digest = hash_openhim_client_password("demo-secret", salt="fixed-salt")
    assert salt == "fixed-salt"
    expected = hashlib.sha512(b"demo-secretfixed-salt").hexdigest()
    assert digest == expected


async def test_provision_openhim_idempotent_and_graceful_401(test_settings: Settings) -> None:
    stored_clients: dict[str, dict[str, Any]] = {}
    stored_channels: dict[str, dict[str, Any]] = {}

    def _handle_openhim(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/clients" and request.method == "GET":
            return httpx.Response(200, json=list(stored_clients.values()))
        if path == "/clients" and request.method == "POST":
            body = json.loads(request.content)
            body["_id"] = f"cid-{len(stored_clients) + 1}"
            stored_clients[body["clientID"]] = body
            return httpx.Response(201, text="Client successfully created")
        if path.startswith("/clients/") and request.method == "PUT":
            body = json.loads(request.content)
            body["_id"] = path.split("/")[-1]
            stored_clients[body["clientID"]] = body
            return httpx.Response(200, text="Client updated")
        if path == "/channels" and request.method == "GET":
            return httpx.Response(200, json=list(stored_channels.values()))
        if path == "/channels" and request.method == "POST":
            body = json.loads(request.content)
            body["_id"] = f"chid-{len(stored_channels) + 1}"
            stored_channels[body["name"]] = body
            return httpx.Response(201, text="Channel successfully created")
        if path.startswith("/channels/") and request.method == "PUT":
            body = json.loads(request.content)
            body["_id"] = path.split("/")[-1]
            stored_channels[body["name"]] = body
            return httpx.Response(200, text="Channel updated")
        return httpx.Response(404)

    with respx.mock(assert_all_called=False) as router:
        router.route(url__startswith=test_settings.openhim_api_url).mock(
            side_effect=_handle_openhim
        )
        async with httpx.AsyncClient() as http:
            assert await provision_openhim(http, test_settings, strict=True) is True
            assert await provision_openhim(http, test_settings, strict=True) is True

    assert set(stored_clients.keys()) == {"external-ehr", "hapi-subscription"}
    assert set(stored_channels.keys()) == {"FHIR-Passthrough", "FHIR-Outbound-Events"}

    # Vérifie le mode dégradé gracieux sur 401
    with respx.mock(assert_all_called=False) as router:
        router.get(f"{test_settings.openhim_api_url}/clients").mock(
            return_value=httpx.Response(401)
        )
        async with httpx.AsyncClient() as http:
            assert await provision_openhim(http, test_settings, strict=False) is False

    meta = build_openhim_metadata(test_settings)
    assert len(meta["Clients"]) == 2
    assert len(meta["Channels"]) == 2


async def test_provision_hapi_subscriptions_idempotent(
    test_settings: Settings,
    fhir_server: InMemoryFhirServer,
) -> None:
    async with httpx.AsyncClient() as http:
        gateway = FhirGateway(
            FhirClient(
                http_client=http,
                base_url=test_settings.fhir_base_url,
                source_urn=test_settings.fhir_source_urn,
            )
        )
        first = await provision_hapi_subscriptions(gateway, test_settings)
        second = await provision_hapi_subscriptions(gateway, test_settings)

    assert len(first["inbound"]) == 4
    assert len(first["outbound"]) == 3
    assert first == second
    assert len(fhir_server.list_raw("Subscription")) == 7

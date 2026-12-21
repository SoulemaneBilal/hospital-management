"""Script CLI idempotent de provisioning OpenHIM (Clients/Channels) et Subscriptions HAPI FHIR."""

import argparse
import asyncio
import base64
import hashlib
import json
import secrets
from pathlib import Path
from typing import Any

import httpx

from app.cli.seed_demo import wait_for_fhir
from app.core.config import Settings, get_settings
from app.fhir.client import FhirClient
from app.fhir.gateway import FhirGateway

INBOUND_SUBSCRIPTION_CRITERIA: tuple[tuple[str, str], ...] = (
    (
        "Location?status=active,suspended,inactive",
        "HMS inbound webhook: Location (wards & beds)",
    ),
    (
        "Device?status=active,inactive",
        "HMS inbound webhook: Device (oxygen equipment)",
    ),
    (
        "BiologicallyDerivedProduct?_lastUpdated=ge2020-01-01",
        "HMS inbound webhook: BiologicallyDerivedProduct (blood products)",
    ),
    (
        "SupplyRequest?status=active,completed,cancelled",
        "HMS inbound webhook: SupplyRequest (reservations)",
    ),
)

OUTBOUND_SUBSCRIPTION_CRITERIA: tuple[tuple[str, str], ...] = (
    (
        "Location?status=active,suspended,inactive",
        "OpenHIM outbound event: Location (wards & beds)",
    ),
    (
        "Device?status=active,inactive",
        "OpenHIM outbound event: Device (oxygen equipment)",
    ),
    (
        "BiologicallyDerivedProduct?_lastUpdated=ge2020-01-01",
        "OpenHIM outbound event: BiologicallyDerivedProduct (blood products)",
    ),
)


def hash_openhim_client_password(
    plain_password: str,
    *,
    salt: str | None = None,
) -> tuple[str, str]:
    """Calcule `(salt, sha512_hex)` compatible avec `basicAuthentication.js` d'OpenHIM v8.

    Dans OpenHIM Core `v8.5.1`, la vérification Basic Auth effectue :
    `hash.update(pass); hash.update(client.passwordSalt)`.
    """
    actual_salt = salt if salt is not None else secrets.token_hex(16)
    digest = hashlib.sha512((plain_password + actual_salt).encode("utf-8")).hexdigest()
    return actual_salt, digest


def build_openhim_metadata(settings: Settings) -> dict[str, list[dict[str, Any]]]:
    """Construit les définitions Clients et Channels OpenHIM (utilisables en API ou Import)."""
    ext_salt, ext_hash = hash_openhim_client_password(settings.openhim_client_password)
    hapi_salt, hapi_hash = hash_openhim_client_password(settings.openhim_hapi_client_password)

    clients: list[dict[str, Any]] = [
        {
            "clientID": settings.openhim_client_id,
            "name": "External EHR (OpenMRS Simulator)",
            "roles": ["fhir-external-ehr"],
            "passwordAlgorithm": "sha512",  # pragma: allowlist secret
            "passwordSalt": ext_salt,
            "passwordHash": ext_hash,
        },
        {
            "clientID": settings.openhim_hapi_client_id,
            "name": "HAPI FHIR Outbound Notifier",
            "roles": ["fhir-internal-notifier"],
            "passwordAlgorithm": "sha512",  # pragma: allowlist secret
            "passwordSalt": hapi_salt,
            "passwordHash": hapi_hash,
        },
    ]

    channels: list[dict[str, Any]] = [
        {
            "name": "FHIR-Passthrough",
            "description": "Flux entrant SIH tiers vers HAPI FHIR R4",
            "urlPattern": "^/fhir/.*$",
            "type": "http",
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "authType": "private",
            "allow": ["fhir-external-ehr", settings.openhim_client_id],
            "status": "enabled",
            "routes": [
                {
                    "name": "HAPI FHIR R4",
                    "type": "http",
                    "host": "hapi-fhir",
                    "port": 8080,
                    "primary": True,
                    "status": "enabled",
                    "forwardAuthHeader": False,
                }
            ],
        },
        {
            "name": "FHIR-Outbound-Events",
            "description": "Flux sortant HAPI FHIR Subscriptions vers SIH tiers (simulateur)",
            "urlPattern": "^/outbound/fhir(/.*)?$",
            "type": "http",
            "methods": ["POST", "PUT", "DELETE"],
            "authType": "private",
            "allow": ["fhir-internal-notifier", settings.openhim_hapi_client_id],
            "status": "enabled",
            "routes": [
                {
                    "name": "External EHR Simulator",
                    "type": "http",
                    "host": settings.simulator_host_internal,
                    "port": settings.simulator_port,
                    "primary": True,
                    "status": "enabled",
                    "forwardAuthHeader": False,
                }
            ],
        },
    ]

    return {"Clients": clients, "Channels": channels}


async def provision_openhim(
    http_client: httpx.AsyncClient,
    settings: Settings,
    *,
    strict: bool = False,
) -> bool:
    """Provisionne les Clients et Channels OpenHIM de façon idempotente.

    Retourne True si le provisioning a réussi, False si ignoré (ex. 401 ou indisponible).
    """
    base_url = settings.openhim_api_url.rstrip("/")
    auth = (settings.openhim_root_email, settings.openhim_root_password)

    try:
        clients_resp = await http_client.get(f"{base_url}/clients", auth=auth)
    except httpx.HTTPError as exc:
        if strict:
            raise RuntimeError(f"OpenHIM API inaccessible ({base_url})") from exc
        print(f"Avertissement : OpenHIM API inaccessible ({base_url}), étape ignorée.")
        return False

    if clients_resp.status_code == 401:
        msg = (
            "OpenHIM API (401) : définissez OPENHIM_ROOT_PASSWORD dans .env avec le mot de "
            "passe choisi dans OpenHIM Console (http://localhost:9000), ou exportez un fichier "
            "d'import via `uv run python -m app.cli.setup_interop --export-openhim "
            "/tmp/openhim-import.json`."
        )
        if strict:
            raise RuntimeError(msg)
        print(f"Avertissement : {msg}")
        return False

    clients_resp.raise_for_status()
    existing_clients = {
        str(c["clientID"]): str(c["_id"])
        for c in clients_resp.json()
        if isinstance(c, dict) and c.get("clientID") and c.get("_id")
    }

    channels_resp = await http_client.get(f"{base_url}/channels", auth=auth)
    channels_resp.raise_for_status()
    existing_channels = {
        str(ch["name"]): str(ch["_id"])
        for ch in channels_resp.json()
        if isinstance(ch, dict) and ch.get("name") and ch.get("_id")
    }

    metadata = build_openhim_metadata(settings)

    for client_def in metadata["Clients"]:
        cid = str(client_def["clientID"])
        if cid in existing_clients:
            put_resp = await http_client.put(
                f"{base_url}/clients/{existing_clients[cid]}",
                json=client_def,
                auth=auth,
            )
            put_resp.raise_for_status()
        else:
            post_resp = await http_client.post(f"{base_url}/clients", json=client_def, auth=auth)
            post_resp.raise_for_status()

    for channel_def in metadata["Channels"]:
        ch_name = str(channel_def["name"])
        if ch_name in existing_channels:
            put_resp = await http_client.put(
                f"{base_url}/channels/{existing_channels[ch_name]}",
                json=channel_def,
                auth=auth,
            )
            put_resp.raise_for_status()
        else:
            post_resp = await http_client.post(f"{base_url}/channels", json=channel_def, auth=auth)
            post_resp.raise_for_status()

    return True


async def provision_hapi_subscriptions(
    gateway: FhirGateway,
    settings: Settings,
) -> dict[str, list[str]]:
    """Enregistre de façon idempotente les Subscriptions entrantes et sortantes sur HAPI FHIR."""
    inbound_ids: list[str] = []
    inbound_headers = [f"X-Webhook-Secret: {settings.fhir_webhook_secret}"]
    for criteria, reason in INBOUND_SUBSCRIPTION_CRITERIA:
        sub_id = await gateway.ensure_subscription(
            criteria=criteria,
            endpoint=settings.backend_webhook_internal_url,
            reason=reason,
            headers=inbound_headers,
        )
        inbound_ids.append(sub_id)

    raw_basic = f"{settings.openhim_hapi_client_id}:{settings.openhim_hapi_client_password}"
    encoded_basic = base64.b64encode(raw_basic.encode("utf-8")).decode("ascii")
    outbound_endpoint = f"{settings.openhim_internal_router_url.rstrip('/')}/outbound/fhir"
    outbound_headers = [f"Authorization: Basic {encoded_basic}"]

    outbound_ids: list[str] = []
    for criteria, reason in OUTBOUND_SUBSCRIPTION_CRITERIA:
        sub_id = await gateway.ensure_subscription(
            criteria=criteria,
            endpoint=outbound_endpoint,
            reason=reason,
            headers=outbound_headers,
        )
        outbound_ids.append(sub_id)

    return {"inbound": inbound_ids, "outbound": outbound_ids}


async def _run(
    settings: Settings,
    *,
    wait_timeout: int,
    strict: bool,
) -> None:
    async with httpx.AsyncClient(
        verify=settings.openhim_verify_ssl,
        timeout=httpx.Timeout(15.0),
    ) as openhim_http:
        openhim_ok = await provision_openhim(openhim_http, settings, strict=strict)
        if openhim_ok:
            print(
                "OpenHIM provisionné : Clients (external-ehr, hapi-subscription) et "
                "Channels (FHIR-Passthrough, FHIR-Outbound-Events)."
            )

    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as fhir_http:
        ready = await wait_for_fhir(
            fhir_http,
            settings.fhir_base_url,
            timeout_seconds=wait_timeout,
        )
        if not ready:
            msg = f"HAPI FHIR ({settings.fhir_base_url}) indisponible, Subscriptions ignorées."
            if strict:
                raise RuntimeError(msg)
            print(f"Avertissement : {msg}")
            return

        gateway = FhirGateway(
            FhirClient(
                http_client=fhir_http,
                base_url=settings.fhir_base_url,
                source_urn=settings.fhir_source_urn,
            )
        )
        subs = await provision_hapi_subscriptions(gateway, settings)
        print(
            f"Subscriptions HAPI FHIR actives : {len(subs['inbound'])} entrantes (FastAPI), "
            f"{len(subs['outbound'])} sortantes (OpenHIM)."
        )


def main() -> None:
    """Point d'entrée CLI."""
    parser = argparse.ArgumentParser(
        description="Provisionne OpenHIM Core et les Subscriptions HAPI FHIR R4.",
    )
    parser.add_argument(
        "--wait-timeout",
        type=int,
        default=60,
        help="Délai max d'attente de HAPI FHIR en secondes (défaut : 60)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Échoue avec un code non nul si OpenHIM ou HAPI FHIR n'est pas joignable/auth",
    )
    parser.add_argument(
        "--export-openhim",
        type=Path,
        default=None,
        help="Exporte un JSON importable dans OpenHIM Console (Export/Import) puis quitte",
    )
    args = parser.parse_args()
    settings = get_settings()
    if args.export_openhim is not None:
        metadata = build_openhim_metadata(settings)
        args.export_openhim.parent.mkdir(parents=True, exist_ok=True)
        args.export_openhim.write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Fichier d'import OpenHIM exporté : {args.export_openhim}")
        return

    asyncio.run(
        _run(
            settings,
            wait_timeout=args.wait_timeout,
            strict=args.strict,
        )
    )


if __name__ == "__main__":
    main()

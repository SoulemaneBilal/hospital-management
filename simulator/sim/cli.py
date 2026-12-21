"""CLI du simulateur de SIH tiers OpenMRS (flux entrant OpenHIM et consultation sortante)."""

import argparse
import asyncio
from typing import cast

import httpx
import uvicorn

from sim.config import get_simulator_settings
from sim.openmrs_client import BedStatusName, OpenMrsClient


async def _cmd_orgs() -> None:
    cfg = get_simulator_settings()
    async with httpx.AsyncClient(timeout=15.0) as http:
        client = OpenMrsClient(
            http,
            router_url=cfg.openhim_router_url,
            client_id=cfg.openhim_client_id,
            client_password=cfg.openhim_client_password,
            source_urn=cfg.simulator_source_urn,
        )
        orgs = await client.list_organizations()
        if not orgs:
            print("Aucun établissement trouvé via OpenHIM.")
            return
        for org in orgs:
            print(f"- Organization/{org['id']} : {org['name']}")


async def _cmd_beds(org_id: str) -> None:
    cfg = get_simulator_settings()
    async with httpx.AsyncClient(timeout=15.0) as http:
        client = OpenMrsClient(
            http,
            router_url=cfg.openhim_router_url,
            client_id=cfg.openhim_client_id,
            client_password=cfg.openhim_client_password,
            source_urn=cfg.simulator_source_urn,
        )
        beds = await client.list_beds(org_id)
        if not beds:
            print(f"Aucun lit trouvé pour Organization/{org_id} via OpenHIM.")
            return
        for bed in beds:
            ward_info = f" ({bed['ward']})" if bed["ward"] else ""
            print(f"- Location/{bed['id']} : {bed['name']}{ward_info} -> {bed['status']}")


async def _cmd_set_bed(bed_id: str, status: BedStatusName) -> None:
    cfg = get_simulator_settings()
    async with httpx.AsyncClient(timeout=15.0) as http:
        client = OpenMrsClient(
            http,
            router_url=cfg.openhim_router_url,
            client_id=cfg.openhim_client_id,
            client_password=cfg.openhim_client_password,
            source_urn=cfg.simulator_source_urn,
        )
        updated = await client.set_bed_status(bed_id, status)
        op_code = (updated.get("operationalStatus") or {}).get("code", "?")
        print(
            f"PUT OpenHIM réussi : Location/{updated.get('id')} ({updated.get('name')}) "
            f"-> {status} (HL7={op_code}, meta.source={cfg.simulator_source_urn})"
        )


async def _cmd_events(*, clear: bool) -> None:
    cfg = get_simulator_settings()
    base = f"http://localhost:{cfg.simulator_port}"
    async with httpx.AsyncClient(timeout=10.0) as http:
        if clear:
            resp = await http.delete(f"{base}/events")
            resp.raise_for_status()
            print(f"Événements effacés : {resp.json().get('cleared', 0)}")
            return
        resp = await http.get(f"{base}/events")
        resp.raise_for_status()
        items = resp.json()
        if not items:
            print("Aucun événement sortant reçu par le simulateur pour l'instant.")
            return
        for ev in items:
            print(
                f"[{ev['timestamp']}] {ev['method']} {ev['resource_type']}/{ev['resource_id']} "
                f"- {ev['summary']} (source={ev['source']})"
            )


def main() -> None:
    """Point d'entrée CLI du simulateur."""
    parser = argparse.ArgumentParser(
        description="Simulateur de SIH tiers (OpenMRS) pour l'interopérabilité OpenHIM.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("serve", help="Démarre le serveur récepteur d'événements sortants (:8090)")
    sub.add_parser("orgs", help="Liste les établissements FHIR via OpenHIM")

    beds_p = sub.add_parser("beds", help="Liste les lits d'un établissement via OpenHIM")
    beds_p.add_argument("--org-id", required=True, help="Identifiant FHIR de l'établissement")

    set_p = sub.add_parser("set-bed", help="Modifie le statut d'un lit via OpenHIM (flux entrant)")
    set_p.add_argument("--bed-id", required=True, help="Identifiant FHIR du lit")
    set_p.add_argument(
        "--status",
        required=True,
        choices=["FREE", "OCCUPIED", "CLEANING", "CLOSED"],
        help="Nouveau statut opérationnel",
    )

    ev_p = sub.add_parser("events", help="Affiche les événements sortants reçus par le simulateur")
    ev_p.add_argument("--clear", action="store_true", help="Vide l'historique des événements")

    args = parser.parse_args()
    cfg = get_simulator_settings()

    if args.command == "serve":
        uvicorn.run(
            "sim.receiver:app",
            host="0.0.0.0",  # noqa: S104
            port=cfg.simulator_port,
        )
    elif args.command == "orgs":
        asyncio.run(_cmd_orgs())
    elif args.command == "beds":
        asyncio.run(_cmd_beds(args.org_id))
    elif args.command == "set-bed":
        asyncio.run(_cmd_set_bed(args.bed_id, cast(BedStatusName, args.status)))
    elif args.command == "events":
        asyncio.run(_cmd_events(clear=args.clear))


if __name__ == "__main__":
    main()

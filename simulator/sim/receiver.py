"""Récepteur HTTP des événements sortants routés par OpenHIM vers le SIH tiers."""

from collections import deque
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Body, FastAPI, Query

from sim.config import SimulatorSettings, get_simulator_settings


def _summarize_resource(resource_type: str, body: dict[str, Any]) -> str:
    if resource_type == "Location":
        name = body.get("name", "?")
        op = (body.get("operationalStatus") or {}).get("code", "?")
        return f"Location '{name}' (operationalStatus={op})"
    if resource_type == "Device":
        names = body.get("deviceName") or []
        label = names[0].get("name", "?") if names and isinstance(names[0], dict) else "?"
        return f"Device '{label}' (status={body.get('status', '?')})"
    if resource_type == "BiologicallyDerivedProduct":
        return f"Blood (status={body.get('status', '?')}, qty={body.get('quantity', '?')})"
    return resource_type


def create_receiver_app(settings: SimulatorSettings | None = None) -> FastAPI:
    """Construit l'application FastAPI réceptrice du simulateur SIH externe."""
    cfg = settings or get_simulator_settings()
    events: deque[dict[str, Any]] = deque(maxlen=200)

    application = FastAPI(
        title="OpenMRS External EHR Simulator",
        version="0.1.0",
    )
    application.state.events = events

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "source_urn": cfg.simulator_source_urn}

    @application.get("/events")
    async def list_events(
        resource_type: Annotated[str | None, Query()] = None,
    ) -> list[dict[str, Any]]:
        items = list(events)
        if resource_type:
            items = [ev for ev in items if ev["resource_type"] == resource_type]
        return items

    @application.delete("/events")
    async def clear_events() -> dict[str, int]:
        count = len(events)
        events.clear()
        return {"cleared": count}

    def _record_or_ignore(
        *,
        method: str,
        resource_type: str,
        resource_id: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        meta = body.get("meta")
        source = meta.get("source") if isinstance(meta, dict) else None
        if source == cfg.simulator_source_urn:
            return {"status": "ignored", "reason": "self_origin"}

        summary = _summarize_resource(resource_type, body)
        entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "method": method,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "source": source or "unknown",
            "summary": summary,
            "raw": body,
        }
        events.appendleft(entry)
        print(
            f"[OPENMRS-SIM] Événement reçu via OpenHIM : {method} "
            f"{resource_type}/{resource_id} ({summary}) [source={entry['source']}]"
        )
        return {"status": "received", "resource_type": resource_type, "resource_id": resource_id}

    @application.post("/outbound/fhir")
    async def receive_post(payload: Annotated[dict[str, Any], Body()]) -> dict[str, Any]:
        res_type = str(payload.get("resourceType") or "Unknown")
        res_id = str(payload.get("id") or "")
        return _record_or_ignore(
            method="POST",
            resource_type=res_type,
            resource_id=res_id,
            body=payload,
        )

    @application.put("/outbound/fhir/{resource_type}/{resource_id}")
    async def receive_put(
        resource_type: str,
        resource_id: str,
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        return _record_or_ignore(
            method="PUT",
            resource_type=resource_type,
            resource_id=resource_id,
            body=payload,
        )

    @application.delete("/outbound/fhir/{resource_type}/{resource_id}")
    async def receive_delete(resource_type: str, resource_id: str) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "method": "DELETE",
            "resource_type": resource_type,
            "resource_id": resource_id,
            "source": "external",
            "summary": f"Suppression {resource_type}/{resource_id}",
            "raw": {},
        }
        events.appendleft(entry)
        print(f"[OPENMRS-SIM] Suppression reçue via OpenHIM : {resource_type}/{resource_id}")
        return {"status": "received", "resource_type": resource_type, "resource_id": resource_id}

    return application


app = create_receiver_app()

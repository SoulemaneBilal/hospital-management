"""Gestionnaire multi-tenant des connexions WebSocket (`/ws/{organization_id}`)."""

from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import WebSocket

from app.core.enums import WsEventType
from app.fhir.constants import normalize_org_id
from app.schemas.ws import WsEvent


class ConnectionManager:
    """Gère les connexions WebSocket actives cloisonnées par établissement."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, organization_id: str, websocket: WebSocket) -> None:
        """Accepte une connexion WebSocket et envoie l'événement initial `CONNECTED`."""
        org_id = normalize_org_id(organization_id)
        await websocket.accept()
        self._connections.setdefault(org_id, set()).add(websocket)

        welcome = WsEvent(
            type=WsEventType.CONNECTED,
            organization_id=org_id,
            timestamp=datetime.now(UTC),
            source="internal",
            payload={"status": "connected"},
        )
        await websocket.send_json(welcome.model_dump(mode="json"))

    def disconnect(self, organization_id: str, websocket: WebSocket) -> None:
        """Retire une connexion WebSocket fermée du registre du tenant."""
        org_id = normalize_org_id(organization_id)
        sockets = self._connections.get(org_id)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._connections.pop(org_id, None)

    def active_count(self, organization_id: str) -> int:
        """Retourne le nombre de connexions actives pour un établissement."""
        return len(self._connections.get(normalize_org_id(organization_id), set()))

    async def broadcast_event(
        self,
        organization_id: str,
        event_type: WsEventType,
        payload: dict[str, Any],
        *,
        source: Literal["internal", "external"] = "internal",
    ) -> None:
        """Diffuse un événement JSON à toutes les sockets connectées sur ce tenant."""
        org_id = normalize_org_id(organization_id)
        sockets = list(self._connections.get(org_id, set()))
        if not sockets:
            return

        event = WsEvent(
            type=event_type,
            organization_id=org_id,
            timestamp=datetime.now(UTC),
            source=source,
            payload=payload,
        )
        encoded = event.model_dump(mode="json")

        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(encoded)
            except Exception:
                dead.append(ws)

        for ws in dead:
            self.disconnect(org_id, ws)

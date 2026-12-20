"""Schéma d'enveloppe des événements temps réel WebSocket."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.core.enums import WsEventType


class WsEvent(BaseModel):
    """Message JSON envoyé par le backend sur `/ws/{organization_id}`."""

    type: WsEventType
    organization_id: str
    timestamp: datetime
    source: Literal["internal", "external"] = "internal"
    payload: dict[str, Any]

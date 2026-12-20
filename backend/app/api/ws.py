"""Endpoint WebSocket temps réel multi-tenant (`/ws/{organization_id}`)."""

import uuid
from collections.abc import AsyncGenerator, Callable

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.enums import Role
from app.core.security import InvalidTokenError, decode_access_token
from app.fhir.constants import normalize_org_id
from app.models.user import User
from app.ws.manager import ConnectionManager

router = APIRouter(tags=["websocket"])


def _extract_ws_token(websocket: WebSocket) -> str | None:
    query_token = websocket.query_params.get("token")
    if query_token and query_token.strip():
        return query_token.strip()

    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        return token or None
    return None


async def _load_user_for_handshake(
    websocket: WebSocket,
    user_id: uuid.UUID,
) -> tuple[bool, Role | None, str | None]:
    """Charge brièvement l'utilisateur puis libère immédiatement la session SQL."""
    db_dep: Callable[[], AsyncGenerator[AsyncSession]] = websocket.app.dependency_overrides.get(
        get_db,
        get_db,
    )
    agen = db_dep()
    try:
        db = await anext(agen)
        user = await db.get(User, user_id)
        if user is None or not user.is_active:
            return False, None, None
        return True, user.role, user.organization_fhir_id
    finally:
        await agen.aclose()


@router.websocket("/ws/{organization_id}")
async def organization_websocket(websocket: WebSocket, organization_id: str) -> None:
    """Canal WebSocket temps réel authentifié par JWT et isolé par établissement."""
    token = _extract_ws_token(websocket)
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    settings_dep: Callable[[], Settings] = websocket.app.dependency_overrides.get(
        get_settings,
        get_settings,
    )
    settings = settings_dep()

    try:
        payload = decode_access_token(token, settings)
        user_id = uuid.UUID(str(payload["sub"]))
    except (InvalidTokenError, ValueError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    is_valid, user_role, user_org_id = await _load_user_for_handshake(websocket, user_id)
    if not is_valid or user_role is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    target_org = normalize_org_id(organization_id)
    if not target_org:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    if user_role != Role.PLATFORM_ADMIN and (
        not user_org_id or normalize_org_id(user_org_id) != target_org
    ):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    manager: ConnectionManager = websocket.app.state.ws_manager
    await manager.connect(target_org, websocket)
    try:
        while True:
            text = await websocket.receive_text()
            if text.strip().lower() == "ping":
                await websocket.send_json({"type": "PONG"})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(target_org, websocket)

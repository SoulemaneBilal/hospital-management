"""Webhook interne HAPI FHIR R4 (`POST /api/v1/webhooks/fhir` et `PUT`/`DELETE` rest-hook)."""

import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, status

from app.api.deps import AppSettings, DbSession, FhirGatewayDep, WsManagerDep
from app.core.enums import AlertResourceType, WsEventType
from app.fhir.constants import normalize_org_id
from app.fhir.webhook_parser import parse_fhir_webhook_payload
from app.schemas.alert import WebhookProcessResult
from app.services import alert_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


async def verify_webhook_secret(
    settings: AppSettings,
    x_webhook_secret: Annotated[str | None, Header(alias="X-Webhook-Secret")] = None,
) -> None:
    """Vérifie en temps constant le secret partagé `X-Webhook-Secret`."""
    if not x_webhook_secret or not hmac.compare_digest(
        x_webhook_secret.encode("utf-8"),
        settings.fhir_webhook_secret.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Secret webhook invalide ou manquant",
        )


WebhookAuth = Annotated[None, Depends(verify_webhook_secret)]


async def _process_webhook_body(
    payload: dict[str, Any],
    *,
    settings: AppSettings,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> WebhookProcessResult:
    parsed_events = parse_fhir_webhook_payload(
        payload,
        internal_source_urn=settings.fhir_source_urn,
    )
    if not parsed_events:
        return WebhookProcessResult(status="ignored", ignored=0, reason="empty_payload")

    processed = 0
    ignored = 0
    first_ignore_reason: str | None = None
    alert_targets: set[tuple[str, AlertResourceType]] = set()

    for event in parsed_events:
        if (
            event.ignored
            or event.organization_id is None
            or event.event_type is None
            or event.payload is None
        ):
            ignored += 1
            if first_ignore_reason is None:
                first_ignore_reason = event.ignore_reason
            continue

        await ws_manager.broadcast_event(
            event.organization_id,
            event.event_type,
            event.payload,
            source="external",
        )
        if event.alert_resource_type is not None:
            alert_targets.add((event.organization_id, event.alert_resource_type))
        processed += 1

    for org_id, alert_type in alert_targets:
        await alert_service.evaluate_alerts_for_resource(
            fhir,
            db,
            tenant_id=org_id,
            resource_type=alert_type,
            ws_manager=ws_manager,
        )

    if processed == 0:
        return WebhookProcessResult(
            status="ignored",
            processed=0,
            ignored=ignored,
            reason=first_ignore_reason,
        )
    return WebhookProcessResult(
        status="processed",
        processed=processed,
        ignored=ignored,
    )


@router.post("/fhir", response_model=WebhookProcessResult)
async def receive_fhir_webhook_post(
    _auth: WebhookAuth,
    payload: Annotated[dict[str, Any], Body()],
    settings: AppSettings,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> WebhookProcessResult:
    """Reçoit une notification FHIR (ressource unitaire ou `Bundle`) via `POST`."""
    return await _process_webhook_body(
        payload,
        settings=settings,
        fhir=fhir,
        db=db,
        ws_manager=ws_manager,
    )


@router.put("/fhir/{resource_type}/{resource_id}", response_model=WebhookProcessResult)
async def receive_fhir_webhook_put(
    resource_type: str,
    resource_id: str,
    _auth: WebhookAuth,
    payload: Annotated[dict[str, Any], Body()],
    settings: AppSettings,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
) -> WebhookProcessResult:
    """Reçoit une notification `rest-hook` native HAPI FHIR R4 (`PUT /{Type}/{id}`)."""
    enriched = dict(payload)
    enriched.setdefault("resourceType", resource_type)
    enriched.setdefault("id", resource_id)
    return await _process_webhook_body(
        enriched,
        settings=settings,
        fhir=fhir,
        db=db,
        ws_manager=ws_manager,
    )


@router.delete("/fhir/{resource_type}/{resource_id}", response_model=WebhookProcessResult)
async def receive_fhir_webhook_delete(
    resource_type: str,
    resource_id: str,
    _auth: WebhookAuth,
    fhir: FhirGatewayDep,
    db: DbSession,
    ws_manager: WsManagerDep,
    organization_id: Annotated[str | None, Query()] = None,
) -> WebhookProcessResult:
    """Reçoit une notification de suppression `rest-hook` HAPI FHIR R4."""
    if not organization_id or not organization_id.strip():
        return WebhookProcessResult(status="acknowledged", processed=0)

    org_id = normalize_org_id(organization_id)
    event_map: dict[str, tuple[WsEventType, AlertResourceType | None]] = {
        "Location": (WsEventType.RESOURCE_DELETED, AlertResourceType.BED),
        "Device": (WsEventType.OXYGEN_DELETED, AlertResourceType.OXYGEN),
        "BiologicallyDerivedProduct": (WsEventType.BLOOD_DELETED, AlertResourceType.BLOOD),
    }
    event_type, alert_type = event_map.get(
        resource_type,
        (WsEventType.RESOURCE_DELETED, None),
    )
    await ws_manager.broadcast_event(
        org_id,
        event_type,
        {"id": resource_id, "resource_type": resource_type},
        source="external",
    )
    if alert_type is not None:
        await alert_service.evaluate_alerts_for_resource(
            fhir,
            db,
            tenant_id=org_id,
            resource_type=alert_type,
            ws_manager=ws_manager,
        )
    return WebhookProcessResult(status="acknowledged", processed=1)

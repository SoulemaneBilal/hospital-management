"""Mapper FHIR R4B `SupplyRequest` / `SupplyDelivery` <-> DTO métier `ReservationOut`."""

from datetime import UTC, datetime
from decimal import Decimal

from fhir.resources.R4B.codeableconcept import CodeableConcept
from fhir.resources.R4B.coding import Coding
from fhir.resources.R4B.identifier import Identifier
from fhir.resources.R4B.period import Period
from fhir.resources.R4B.quantity import Quantity
from fhir.resources.R4B.reference import Reference
from fhir.resources.R4B.supplydelivery import SupplyDelivery, SupplyDeliverySuppliedItem
from fhir.resources.R4B.supplyrequest import SupplyRequest

from app.core.enums import ReservableResourceType, ReservationStatus
from app.fhir.client import ensure_tenant_tag, get_meta_tag, upsert_meta_tag
from app.fhir.constants import (
    RESERVATION_BENEFICIARY_IDENTIFIER_SYSTEM,
    RESERVATION_ITEM_SYSTEM,
    RESERVATION_KIND_TAG_SYSTEM,
    RESERVATION_TARGET_TAG_SYSTEM,
    TENANT_TAG_SYSTEM,
    extract_reference_id,
)
from app.schemas.reservation import ReservationCreate, ReservationOut

_FHIR_TYPE_BY_KIND: dict[ReservableResourceType, str] = {
    ReservableResourceType.BED: "Location",
    ReservableResourceType.OXYGEN: "Device",
    ReservableResourceType.BLOOD: "BiologicallyDerivedProduct",
}

_STATUS_TO_FHIR: dict[ReservationStatus, str] = {
    ReservationStatus.ACTIVE: "active",
    ReservationStatus.FULFILLED: "completed",
    ReservationStatus.CANCELLED: "cancelled",
}

_FHIR_TO_STATUS: dict[str, ReservationStatus] = {
    "active": ReservationStatus.ACTIVE,
    "completed": ReservationStatus.FULFILLED,
    "cancelled": ReservationStatus.CANCELLED,
}


def build_supply_request(
    payload: ReservationCreate,
    tenant_id: str,
    *,
    target_label: str | None = None,
) -> SupplyRequest:
    """Construit un `SupplyRequest` FHIR R4B représentant une réservation temporaire."""
    fhir_resource_type = _FHIR_TYPE_BY_KIND[payload.resource_type]
    occurrence_period: Period | None = None
    if payload.expires_at is not None:
        end_dt = (
            payload.expires_at
            if payload.expires_at.tzinfo is not None
            else payload.expires_at.replace(tzinfo=UTC)
        )
        occurrence_period = Period(end=end_dt)

    reason_text = payload.reason.strip() if payload.reason else ""
    request = SupplyRequest(
        status="active",
        identifier=[
            Identifier(
                system=RESERVATION_BENEFICIARY_IDENTIFIER_SYSTEM,
                value=payload.reserved_for.strip(),
            )
        ],
        itemCodeableConcept=CodeableConcept(
            coding=[
                Coding(
                    system=RESERVATION_ITEM_SYSTEM,
                    code=f"{fhir_resource_type}/{payload.target_fhir_id}",
                )
            ],
            text=target_label,
        ),
        quantity=Quantity(value=Decimal(payload.quantity), unit="unit"),
        occurrencePeriod=occurrence_period,
        reasonCode=[CodeableConcept(text=reason_text)] if reason_text else None,
    )
    ensure_tenant_tag(request, tenant_id)
    upsert_meta_tag(request, RESERVATION_KIND_TAG_SYSTEM, payload.resource_type.value)
    upsert_meta_tag(request, RESERVATION_TARGET_TAG_SYSTEM, payload.target_fhir_id)
    return request


def set_supply_request_status(
    request: SupplyRequest,
    status: ReservationStatus,
) -> SupplyRequest:
    """Met à jour le statut d'un `SupplyRequest`."""
    request.status = _STATUS_TO_FHIR[status]
    return request


def build_supply_delivery(reservation: ReservationOut, tenant_id: str) -> SupplyDelivery:
    """Construit un `SupplyDelivery` FHIR R4B lors de la confirmation d'une réservation."""
    fhir_resource_type = _FHIR_TYPE_BY_KIND[reservation.resource_type]
    delivery = SupplyDelivery(
        status="completed",
        basedOn=[Reference(reference=f"SupplyRequest/{reservation.id}")],
        suppliedItem=SupplyDeliverySuppliedItem(
            itemCodeableConcept=CodeableConcept(
                coding=[
                    Coding(
                        system=RESERVATION_ITEM_SYSTEM,
                        code=f"{fhir_resource_type}/{reservation.target_fhir_id}",
                    )
                ],
                text=reservation.target_label,
            ),
            quantity=Quantity(value=Decimal(reservation.quantity), unit="unit"),
        ),
        occurrenceDateTime=datetime.now(UTC),
    )
    ensure_tenant_tag(delivery, tenant_id)
    return delivery


def reservation_to_dto(request: SupplyRequest) -> ReservationOut:
    """Convertit un `SupplyRequest` FHIR en DTO métier `ReservationOut`."""
    org_id = extract_reference_id(get_meta_tag(request, TENANT_TAG_SYSTEM))
    kind_raw = get_meta_tag(request, RESERVATION_KIND_TAG_SYSTEM)
    resource_type = ReservableResourceType(kind_raw) if kind_raw else ReservableResourceType.BED

    target_id = get_meta_tag(request, RESERVATION_TARGET_TAG_SYSTEM) or ""
    target_label: str | None = None
    if request.itemCodeableConcept is not None:
        if request.itemCodeableConcept.text:
            target_label = str(request.itemCodeableConcept.text)
        if not target_id and request.itemCodeableConcept.coding:
            code = request.itemCodeableConcept.coding[0].code
            target_id = extract_reference_id(str(code) if code else None) or ""

    reserved_for = ""
    for ident in request.identifier or []:
        if ident.system == RESERVATION_BENEFICIARY_IDENTIFIER_SYSTEM and ident.value:
            reserved_for = str(ident.value)
            break

    reason: str | None = None
    if request.reasonCode and request.reasonCode[0].text:
        reason = str(request.reasonCode[0].text)

    expires_at: datetime | None = None
    if request.occurrencePeriod and request.occurrencePeriod.end:
        end_val = request.occurrencePeriod.end
        if isinstance(end_val, datetime):
            expires_at = end_val
        else:
            expires_at = datetime.fromisoformat(str(end_val))

    qty = (
        int(request.quantity.value)
        if request.quantity and request.quantity.value is not None
        else 1
    )
    status = _FHIR_TO_STATUS.get(str(request.status or "active"), ReservationStatus.ACTIVE)

    return ReservationOut(
        id=str(request.id or ""),
        organization_fhir_id=org_id or "",
        resource_type=resource_type,
        target_fhir_id=target_id,
        target_label=target_label,
        quantity=qty,
        reserved_for=reserved_for,
        reason=reason,
        status=status,
        expires_at=expires_at,
    )

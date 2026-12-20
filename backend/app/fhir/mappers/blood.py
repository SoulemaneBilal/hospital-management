"""Mapper FHIR R4B `BiologicallyDerivedProduct` <-> DTO métier `BloodProductOut`."""

from contextlib import suppress
from datetime import date, datetime

from fhir.resources.R4B.biologicallyderivedproduct import (
    BiologicallyDerivedProduct,
    BiologicallyDerivedProductStorage,
)
from fhir.resources.R4B.codeableconcept import CodeableConcept
from fhir.resources.R4B.coding import Coding
from fhir.resources.R4B.identifier import Identifier
from fhir.resources.R4B.period import Period

from app.core.enums import BloodComponent, BloodGroup, BloodProductStatus
from app.fhir.client import ensure_tenant_tag, get_meta_tag, upsert_meta_tag
from app.fhir.constants import (
    BLOOD_COMPONENT_SYSTEM,
    BLOOD_GROUP_SYSTEM,
    BLOOD_LOT_IDENTIFIER_SYSTEM,
    BLOOD_STATUS_TAG_SYSTEM,
    TENANT_TAG_SYSTEM,
    extract_reference_id,
)
from app.schemas.blood import BloodProductCreate, BloodProductOut, BloodProductUpdate


def _set_lot_number(product: BiologicallyDerivedProduct, lot_number: str | None) -> None:
    existing = [
        ident for ident in (product.identifier or []) if ident.system != BLOOD_LOT_IDENTIFIER_SYSTEM
    ]
    cleaned = lot_number.strip() if lot_number else ""
    if cleaned:
        existing.append(Identifier(system=BLOOD_LOT_IDENTIFIER_SYSTEM, value=cleaned))
    product.identifier = existing or None


def _get_lot_number(product: BiologicallyDerivedProduct) -> str | None:
    for ident in product.identifier or []:
        if ident.system == BLOOD_LOT_IDENTIFIER_SYSTEM and ident.value:
            return str(ident.value)
    return None


def _set_expiration_date(product: BiologicallyDerivedProduct, expiration_date: date | None) -> None:
    if expiration_date is None:
        product.storage = None
        return
    product.storage = [
        BiologicallyDerivedProductStorage(
            duration=Period(end=f"{expiration_date.isoformat()}T23:59:59Z")
        )
    ]


def _get_expiration_date(product: BiologicallyDerivedProduct) -> date | None:
    if not product.storage:
        return None
    duration = product.storage[0].duration
    if duration is None or duration.end is None:
        return None
    end_val = duration.end
    if isinstance(end_val, datetime):
        return end_val.date()
    if isinstance(end_val, date):
        return end_val
    return date.fromisoformat(str(end_val)[:10])


def _set_product_code(
    product: BiologicallyDerivedProduct,
    blood_group: BloodGroup,
    component: BloodComponent,
) -> None:
    product.productCode = CodeableConcept(
        coding=[
            Coding(system=BLOOD_GROUP_SYSTEM, code=blood_group.value),
            Coding(system=BLOOD_COMPONENT_SYSTEM, code=component.value),
        ]
    )


def _resolve_blood_group_and_component(
    product: BiologicallyDerivedProduct,
) -> tuple[BloodGroup, BloodComponent]:
    blood_group = BloodGroup.O_POS
    component = BloodComponent.PACKED_RED_CELLS
    if product.productCode and product.productCode.coding:
        for coding in product.productCode.coding:
            if coding.system == BLOOD_GROUP_SYSTEM and coding.code:
                with suppress(ValueError):
                    blood_group = BloodGroup(str(coding.code))
            elif coding.system == BLOOD_COMPONENT_SYSTEM and coding.code:
                with suppress(ValueError):
                    component = BloodComponent(str(coding.code))
    return blood_group, component


def apply_blood_status(
    product: BiologicallyDerivedProduct,
    status: BloodProductStatus,
    *,
    quantity: int | None = None,
) -> BiologicallyDerivedProduct:
    """Met à jour le statut FHIR/métier et la quantité d'un produit sanguin."""
    if quantity is not None:
        product.quantity = quantity
    effective_qty = int(product.quantity) if product.quantity is not None else 0
    product.status = (
        "available"
        if status == BloodProductStatus.AVAILABLE and effective_qty > 0
        else "unavailable"
    )
    upsert_meta_tag(product, BLOOD_STATUS_TAG_SYSTEM, status.value)
    return product


def _resolve_blood_status(product: BiologicallyDerivedProduct) -> BloodProductStatus:
    tag_val = get_meta_tag(product, BLOOD_STATUS_TAG_SYSTEM)
    if product.status == "available":
        return BloodProductStatus.AVAILABLE
    if tag_val:
        try:
            parsed = BloodProductStatus(tag_val)
            if parsed != BloodProductStatus.AVAILABLE:
                return parsed
        except ValueError:
            pass
    return BloodProductStatus.DISTRIBUTED


def build_blood_resource(
    payload: BloodProductCreate,
    tenant_id: str,
) -> BiologicallyDerivedProduct:
    """Construit une ressource `BiologicallyDerivedProduct` taguée par tenant."""
    product = BiologicallyDerivedProduct(
        productCategory="fluid",
        quantity=payload.quantity,
    )
    _set_product_code(product, payload.blood_group, payload.component)
    _set_lot_number(product, payload.lot_number)
    _set_expiration_date(product, payload.expiration_date)
    ensure_tenant_tag(product, tenant_id)
    return apply_blood_status(product, payload.status, quantity=payload.quantity)


def update_blood_resource(
    existing: BiologicallyDerivedProduct,
    payload: BloodProductUpdate,
) -> BiologicallyDerivedProduct:
    """Applique une mise à jour partielle sur un produit sanguin."""
    current_group, current_component = _resolve_blood_group_and_component(existing)
    if payload.blood_group is not None or payload.component is not None:
        _set_product_code(
            existing,
            payload.blood_group or current_group,
            payload.component or current_component,
        )
    if payload.lot_number is not None:
        _set_lot_number(existing, payload.lot_number)
    if payload.expiration_date is not None:
        _set_expiration_date(existing, payload.expiration_date)
    if payload.quantity is not None:
        current_status = _resolve_blood_status(existing)
        apply_blood_status(existing, current_status, quantity=payload.quantity)
    return existing


def blood_to_dto(product: BiologicallyDerivedProduct) -> BloodProductOut:
    """Convertit un `BiologicallyDerivedProduct` en DTO métier `BloodProductOut`."""
    blood_group, component = _resolve_blood_group_and_component(product)
    org_id = extract_reference_id(get_meta_tag(product, TENANT_TAG_SYSTEM))

    return BloodProductOut(
        id=str(product.id or ""),
        organization_fhir_id=org_id or "",
        blood_group=blood_group,
        component=component,
        status=_resolve_blood_status(product),
        quantity=int(product.quantity) if product.quantity is not None else 0,
        lot_number=_get_lot_number(product),
        expiration_date=_get_expiration_date(product),
    )

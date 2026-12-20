"""Route de synthèse consolidée du tableau de bord (`/api/v1/dashboard/summary`)."""

from collections import Counter
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import DbSession, FhirGatewayDep, TenantId
from app.core.enums import BloodProductStatus, ReservationStatus
from app.models.alert import InAppNotification
from app.schemas.dashboard import BedSummary, BloodSummary, DashboardSummaryOut, OxygenSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
async def get_dashboard_summary(
    tenant_id: TenantId,
    fhir: FhirGatewayDep,
    db: DbSession,
    ward_id: Annotated[str | None, Query()] = None,
) -> DashboardSummaryOut:
    """Retourne les compteurs consolidés Lits / Oxygène / Sang / Réservations / Alertes."""
    beds = await fhir.list_beds(tenant_id, ward_id=ward_id)
    oxygen = await fhir.list_oxygen(tenant_id, ward_id=ward_id)
    blood = await fhir.list_blood(tenant_id)
    reservations = await fhir.list_reservations(tenant_id, status=ReservationStatus.ACTIVE)

    unread_stmt = select(func.count(InAppNotification.id)).where(
        InAppNotification.organization_fhir_id == tenant_id,
        InAppNotification.is_read.is_(False),
    )
    unread_count = int((await db.execute(unread_stmt)).scalar_one() or 0)

    bed_status_counts = Counter(bed.status.value for bed in beds)
    oxygen_status_counts = Counter(dev.status.value for dev in oxygen)
    oxygen_type_counts = Counter(dev.device_type.value for dev in oxygen)

    available_by_group: dict[str, int] = {}
    total_blood_units = 0
    available_blood_units = 0
    for prod in blood:
        total_blood_units += prod.quantity
        if prod.status == BloodProductStatus.AVAILABLE and prod.quantity > 0:
            available_blood_units += prod.quantity
            group_key = prod.blood_group.value
            available_by_group[group_key] = available_by_group.get(group_key, 0) + prod.quantity

    return DashboardSummaryOut(
        organization_fhir_id=tenant_id,
        ward_id=ward_id,
        beds=BedSummary(total=len(beds), by_status=dict(bed_status_counts)),
        oxygen=OxygenSummary(
            total=len(oxygen),
            by_status=dict(oxygen_status_counts),
            by_type=dict(oxygen_type_counts),
        ),
        blood=BloodSummary(
            total_units=total_blood_units,
            available_units=available_blood_units,
            available_by_group=available_by_group,
        ),
        active_reservations=len(reservations),
        unread_notifications=unread_count,
    )

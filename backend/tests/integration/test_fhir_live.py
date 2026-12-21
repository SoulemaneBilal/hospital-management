"""Test d'intégration smoke contre une instance HAPI FHIR R4 réelle."""

import httpx
import pytest
from fhir.resources.R4B.organization import Organization
from fhir.resources.R4B.supplyrequest import SupplyRequest

from app.core.config import get_settings
from app.core.enums import (
    BedStatus,
    BloodComponent,
    BloodGroup,
    OxygenDeviceStatus,
    OxygenDeviceType,
    ReservableResourceType,
)
from app.fhir.client import FhirClient
from app.fhir.gateway import FhirGateway
from app.schemas.bed import BedCreate
from app.schemas.blood import BloodProductCreate
from app.schemas.organization import OrganizationCreate
from app.schemas.oxygen import OxygenDeviceCreate
from app.schemas.reservation import ReservationCreate
from app.schemas.ward import WardCreate


@pytest.mark.integration
async def test_hapi_fhir_live_all_resources_roundtrip() -> None:
    """Vérifie création, recherche R4 et nettoyage des 5 ressources cliniques sur HAPI FHIR."""
    settings = get_settings()
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as http_client:
        client = FhirClient(
            http_client=http_client,
            base_url=settings.fhir_base_url,
            source_urn=settings.fhir_source_urn,
        )
        gateway = FhirGateway(client)

        org_id: str | None = None
        ward_id: str | None = None
        bed_id: str | None = None
        oxygen_id: str | None = None
        blood_id: str | None = None
        reservation_id: str | None = None

        try:
            org = await gateway.create_organization(
                OrganizationCreate(name="Integration Test Hospital", city="Dakar")
            )
            org_id = org.id
            assert org_id

            ward = await gateway.create_ward(org_id, WardCreate(name="Intégration Réa"))
            ward_id = ward.id

            bed = await gateway.create_bed(
                org_id,
                BedCreate(name="Lit IT-1", ward_id=ward_id, status=BedStatus.FREE),
                ward_name=ward.name,
            )
            bed_id = bed.id

            oxygen = await gateway.create_oxygen(
                org_id,
                OxygenDeviceCreate(
                    name="O2 IT-1",
                    device_type=OxygenDeviceType.CONCENTRATOR,
                    ward_id=ward_id,
                    status=OxygenDeviceStatus.AVAILABLE,
                    level_percent=90,
                ),
                ward_name=ward.name,
            )
            oxygen_id = oxygen.id

            blood = await gateway.create_blood(
                org_id,
                BloodProductCreate(
                    blood_group=BloodGroup.O_NEG,
                    component=BloodComponent.PACKED_RED_CELLS,
                    quantity=2,
                ),
            )
            blood_id = blood.id

            reservation = await gateway.create_reservation(
                org_id,
                ReservationCreate(
                    resource_type=ReservableResourceType.BED,
                    target_fhir_id=bed_id,
                    quantity=1,
                    reserved_for="Patient Intégration",
                ),
                target_label=bed.name,
            )
            reservation_id = reservation.id

            assert any(w.id == ward_id for w in await gateway.list_wards(org_id))
            assert any(b.id == bed_id for b in await gateway.list_beds(org_id))
            assert any(d.id == oxygen_id for d in await gateway.list_oxygen(org_id))
            assert any(p.id == blood_id for p in await gateway.list_blood(org_id))
            assert any(r.id == reservation_id for r in await gateway.list_reservations(org_id))
        finally:
            if org_id and reservation_id:
                await client.delete(
                    SupplyRequest,
                    "SupplyRequest",
                    reservation_id,
                    tenant_id=org_id,
                )
            if org_id and blood_id:
                await gateway.delete_blood(org_id, blood_id)
            if org_id and oxygen_id:
                await gateway.delete_oxygen(org_id, oxygen_id)
            if org_id and bed_id:
                await gateway.delete_bed(org_id, bed_id)
            if org_id and ward_id:
                await gateway.delete_ward(org_id, ward_id)
            if org_id:
                await client.delete(Organization, "Organization", org_id)

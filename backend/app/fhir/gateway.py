"""Façade métier confinée au-dessus de `FhirClient` et des mappers `fhir.resources.R4B`.

Permet aux services et routeurs de manipuler exclusivement des DTO métier
sans jamais importer de classes `fhir.resources.R4B`.
"""

from fhir.resources.R4B.biologicallyderivedproduct import BiologicallyDerivedProduct
from fhir.resources.R4B.device import Device
from fhir.resources.R4B.location import Location
from fhir.resources.R4B.organization import Organization
from fhir.resources.R4B.subscription import Subscription, SubscriptionChannel
from fhir.resources.R4B.supplyrequest import SupplyRequest

from app.core.enums import (
    BedStatus,
    BloodComponent,
    BloodGroup,
    BloodProductStatus,
    OxygenDeviceStatus,
    OxygenDeviceType,
    ReservableResourceType,
    ReservationStatus,
)
from app.fhir.client import FhirClient
from app.fhir.constants import org_reference, tenant_tag_query
from app.fhir.exceptions import FhirNotFoundError
from app.fhir.mappers import (
    apply_bed_status,
    apply_blood_status,
    apply_oxygen_status,
    bed_to_dto,
    blood_to_dto,
    build_bed_location,
    build_blood_resource,
    build_organization_resource,
    build_oxygen_device,
    build_supply_delivery,
    build_supply_request,
    build_ward_location,
    is_bed,
    is_ward,
    organization_to_dto,
    oxygen_to_dto,
    reservation_to_dto,
    set_supply_request_status,
    update_bed_location,
    update_blood_resource,
    update_organization_resource,
    update_oxygen_device,
    update_ward_location,
    ward_to_dto,
)
from app.schemas.bed import BedCreate, BedOut, BedUpdate
from app.schemas.blood import BloodProductCreate, BloodProductOut, BloodProductUpdate
from app.schemas.organization import OrganizationCreate, OrganizationOut, OrganizationUpdate
from app.schemas.oxygen import OxygenDeviceCreate, OxygenDeviceOut, OxygenDeviceUpdate
from app.schemas.reservation import ReservationCreate, ReservationOut
from app.schemas.ward import WardCreate, WardOut, WardUpdate

_DEFAULT_PAGE_SIZE = "200"


class FhirGateway:
    """Façade DTO <-> HAPI FHIR R4B exposée aux services applicatifs."""

    def __init__(self, client: FhirClient) -> None:
        self._client = client

    # --- Organizations ---

    async def list_organizations(self) -> list[OrganizationOut]:
        orgs = await self._client.search(
            Organization,
            "Organization",
            params={"_count": _DEFAULT_PAGE_SIZE},
        )
        return [organization_to_dto(org) for org in orgs]

    async def get_organization(self, org_id: str) -> OrganizationOut:
        org = await self._client.read(Organization, "Organization", org_id)
        return organization_to_dto(org)

    async def create_organization(self, payload: OrganizationCreate) -> OrganizationOut:
        created = await self._client.create(build_organization_resource(payload))
        return organization_to_dto(created)

    async def update_organization(
        self,
        org_id: str,
        payload: OrganizationUpdate,
    ) -> OrganizationOut:
        existing = await self._client.read(Organization, "Organization", org_id)
        updated = await self._client.update(update_organization_resource(existing, payload))
        return organization_to_dto(updated)

    # --- Wards (Location physicalType=wa) ---

    async def list_wards(self, tenant_id: str) -> list[WardOut]:
        locations = await self._client.search(
            Location,
            "Location",
            params={"organization": org_reference(tenant_id), "_count": _DEFAULT_PAGE_SIZE},
            tenant_id=tenant_id,
        )
        return [ward_to_dto(loc) for loc in locations if is_ward(loc)]

    async def get_ward(self, tenant_id: str, ward_id: str) -> WardOut:
        loc = await self._client.read(Location, "Location", ward_id, tenant_id=tenant_id)
        if not is_ward(loc):
            raise FhirNotFoundError("Service introuvable")
        return ward_to_dto(loc)

    async def create_ward(self, tenant_id: str, payload: WardCreate) -> WardOut:
        created = await self._client.create(build_ward_location(payload, tenant_id))
        return ward_to_dto(created)

    async def update_ward(
        self,
        tenant_id: str,
        ward_id: str,
        payload: WardUpdate,
    ) -> WardOut:
        loc = await self._client.read(Location, "Location", ward_id, tenant_id=tenant_id)
        if not is_ward(loc):
            raise FhirNotFoundError("Service introuvable")
        updated = await self._client.update(
            update_ward_location(loc, payload),
            tenant_id=tenant_id,
        )
        return ward_to_dto(updated)

    async def delete_ward(self, tenant_id: str, ward_id: str) -> None:
        loc = await self._client.read(Location, "Location", ward_id, tenant_id=tenant_id)
        if not is_ward(loc):
            raise FhirNotFoundError("Service introuvable")
        await self._client.delete(Location, "Location", ward_id, tenant_id=tenant_id)

    # --- Beds (Location physicalType=bd) ---

    async def list_beds(
        self,
        tenant_id: str,
        *,
        ward_id: str | None = None,
        status: BedStatus | None = None,
    ) -> list[BedOut]:
        locations = await self._client.search(
            Location,
            "Location",
            params={"organization": org_reference(tenant_id), "_count": _DEFAULT_PAGE_SIZE},
            tenant_id=tenant_id,
        )
        beds = [bed_to_dto(loc) for loc in locations if is_bed(loc)]
        if ward_id is not None:
            beds = [bed for bed in beds if bed.ward_id == ward_id]
        if status is not None:
            beds = [bed for bed in beds if bed.status == status]
        return beds

    async def get_bed(self, tenant_id: str, bed_id: str) -> BedOut:
        loc = await self._client.read(Location, "Location", bed_id, tenant_id=tenant_id)
        if not is_bed(loc):
            raise FhirNotFoundError("Lit introuvable")
        return bed_to_dto(loc)

    async def create_bed(
        self,
        tenant_id: str,
        payload: BedCreate,
        *,
        ward_name: str,
    ) -> BedOut:
        created = await self._client.create(
            build_bed_location(payload, tenant_id, ward_name=ward_name)
        )
        return bed_to_dto(created)

    async def update_bed(
        self,
        tenant_id: str,
        bed_id: str,
        payload: BedUpdate,
        *,
        ward_name: str | None = None,
    ) -> BedOut:
        loc = await self._client.read(Location, "Location", bed_id, tenant_id=tenant_id)
        if not is_bed(loc):
            raise FhirNotFoundError("Lit introuvable")
        updated = await self._client.update(
            update_bed_location(loc, payload, ward_name=ward_name),
            tenant_id=tenant_id,
        )
        return bed_to_dto(updated)

    async def update_bed_status(
        self,
        tenant_id: str,
        bed_id: str,
        new_status: BedStatus,
    ) -> tuple[BedOut, BedStatus]:
        loc = await self._client.read(Location, "Location", bed_id, tenant_id=tenant_id)
        if not is_bed(loc):
            raise FhirNotFoundError("Lit introuvable")
        previous_status = bed_to_dto(loc).status
        updated = await self._client.update(
            apply_bed_status(loc, new_status),
            tenant_id=tenant_id,
        )
        return bed_to_dto(updated), previous_status

    async def delete_bed(self, tenant_id: str, bed_id: str) -> None:
        loc = await self._client.read(Location, "Location", bed_id, tenant_id=tenant_id)
        if not is_bed(loc):
            raise FhirNotFoundError("Lit introuvable")
        await self._client.delete(Location, "Location", bed_id, tenant_id=tenant_id)

    # --- Oxygen Devices (Device) ---

    async def list_oxygen(
        self,
        tenant_id: str,
        *,
        ward_id: str | None = None,
        device_type: OxygenDeviceType | None = None,
        status: OxygenDeviceStatus | None = None,
    ) -> list[OxygenDeviceOut]:
        devices = await self._client.search(
            Device,
            "Device",
            params={"organization": org_reference(tenant_id), "_count": _DEFAULT_PAGE_SIZE},
            tenant_id=tenant_id,
        )
        items = [oxygen_to_dto(dev) for dev in devices]
        if ward_id is not None:
            items = [item for item in items if item.ward_id == ward_id]
        if device_type is not None:
            items = [item for item in items if item.device_type == device_type]
        if status is not None:
            items = [item for item in items if item.status == status]
        return items

    async def get_oxygen(self, tenant_id: str, device_id: str) -> OxygenDeviceOut:
        dev = await self._client.read(Device, "Device", device_id, tenant_id=tenant_id)
        return oxygen_to_dto(dev)

    async def create_oxygen(
        self,
        tenant_id: str,
        payload: OxygenDeviceCreate,
        *,
        ward_name: str | None = None,
    ) -> OxygenDeviceOut:
        created = await self._client.create(
            build_oxygen_device(payload, tenant_id, ward_name=ward_name)
        )
        return oxygen_to_dto(created)

    async def update_oxygen(
        self,
        tenant_id: str,
        device_id: str,
        payload: OxygenDeviceUpdate,
        *,
        ward_name: str | None = None,
    ) -> OxygenDeviceOut:
        dev = await self._client.read(Device, "Device", device_id, tenant_id=tenant_id)
        updated = await self._client.update(
            update_oxygen_device(dev, payload, ward_name=ward_name),
            tenant_id=tenant_id,
        )
        return oxygen_to_dto(updated)

    async def update_oxygen_status(
        self,
        tenant_id: str,
        device_id: str,
        new_status: OxygenDeviceStatus,
        *,
        level_percent: int | None = None,
    ) -> tuple[OxygenDeviceOut, OxygenDeviceStatus]:
        dev = await self._client.read(Device, "Device", device_id, tenant_id=tenant_id)
        previous_status = oxygen_to_dto(dev).status
        updated = await self._client.update(
            apply_oxygen_status(dev, new_status, level_percent=level_percent),
            tenant_id=tenant_id,
        )
        return oxygen_to_dto(updated), previous_status

    async def delete_oxygen(self, tenant_id: str, device_id: str) -> None:
        await self._client.delete(Device, "Device", device_id, tenant_id=tenant_id)

    # --- Blood Products (BiologicallyDerivedProduct) ---

    async def list_blood(
        self,
        tenant_id: str,
        *,
        blood_group: BloodGroup | None = None,
        component: BloodComponent | None = None,
        status: BloodProductStatus | None = None,
    ) -> list[BloodProductOut]:
        products = await self._client.search(
            BiologicallyDerivedProduct,
            "BiologicallyDerivedProduct",
            params={"_tag": tenant_tag_query(tenant_id), "_count": _DEFAULT_PAGE_SIZE},
            tenant_id=tenant_id,
        )
        items = [blood_to_dto(prod) for prod in products]
        if blood_group is not None:
            items = [item for item in items if item.blood_group == blood_group]
        if component is not None:
            items = [item for item in items if item.component == component]
        if status is not None:
            items = [item for item in items if item.status == status]
        return items

    async def get_blood(self, tenant_id: str, product_id: str) -> BloodProductOut:
        prod = await self._client.read(
            BiologicallyDerivedProduct,
            "BiologicallyDerivedProduct",
            product_id,
            tenant_id=tenant_id,
        )
        return blood_to_dto(prod)

    async def create_blood(
        self,
        tenant_id: str,
        payload: BloodProductCreate,
    ) -> BloodProductOut:
        created = await self._client.create(build_blood_resource(payload, tenant_id))
        return blood_to_dto(created)

    async def update_blood(
        self,
        tenant_id: str,
        product_id: str,
        payload: BloodProductUpdate,
    ) -> BloodProductOut:
        prod = await self._client.read(
            BiologicallyDerivedProduct,
            "BiologicallyDerivedProduct",
            product_id,
            tenant_id=tenant_id,
        )
        updated = await self._client.update(
            update_blood_resource(prod, payload),
            tenant_id=tenant_id,
        )
        return blood_to_dto(updated)

    async def update_blood_status(
        self,
        tenant_id: str,
        product_id: str,
        new_status: BloodProductStatus,
        *,
        quantity: int | None = None,
    ) -> tuple[BloodProductOut, BloodProductStatus]:
        prod = await self._client.read(
            BiologicallyDerivedProduct,
            "BiologicallyDerivedProduct",
            product_id,
            tenant_id=tenant_id,
        )
        previous_status = blood_to_dto(prod).status
        updated = await self._client.update(
            apply_blood_status(prod, new_status, quantity=quantity),
            tenant_id=tenant_id,
        )
        return blood_to_dto(updated), previous_status

    async def delete_blood(self, tenant_id: str, product_id: str) -> None:
        await self._client.delete(
            BiologicallyDerivedProduct,
            "BiologicallyDerivedProduct",
            product_id,
            tenant_id=tenant_id,
        )

    # --- Reservations (SupplyRequest / SupplyDelivery) ---

    async def list_reservations(
        self,
        tenant_id: str,
        *,
        status: ReservationStatus | None = None,
        resource_type: ReservableResourceType | None = None,
    ) -> list[ReservationOut]:
        requests = await self._client.search(
            SupplyRequest,
            "SupplyRequest",
            params={"_tag": tenant_tag_query(tenant_id), "_count": _DEFAULT_PAGE_SIZE},
            tenant_id=tenant_id,
        )
        items = [reservation_to_dto(req) for req in requests]
        if status is not None:
            items = [item for item in items if item.status == status]
        if resource_type is not None:
            items = [item for item in items if item.resource_type == resource_type]
        return items

    async def get_reservation(self, tenant_id: str, reservation_id: str) -> ReservationOut:
        req = await self._client.read(
            SupplyRequest,
            "SupplyRequest",
            reservation_id,
            tenant_id=tenant_id,
        )
        return reservation_to_dto(req)

    async def create_reservation(
        self,
        tenant_id: str,
        payload: ReservationCreate,
        *,
        target_label: str | None = None,
    ) -> ReservationOut:
        created = await self._client.create(
            build_supply_request(payload, tenant_id, target_label=target_label)
        )
        return reservation_to_dto(created)

    async def update_reservation_status(
        self,
        tenant_id: str,
        reservation_id: str,
        new_status: ReservationStatus,
    ) -> ReservationOut:
        req = await self._client.read(
            SupplyRequest,
            "SupplyRequest",
            reservation_id,
            tenant_id=tenant_id,
        )
        updated = await self._client.update(
            set_supply_request_status(req, new_status),
            tenant_id=tenant_id,
        )
        return reservation_to_dto(updated)

    async def create_supply_delivery(
        self,
        tenant_id: str,
        reservation: ReservationOut,
    ) -> str:
        delivery = await self._client.create(build_supply_delivery(reservation, tenant_id))
        return str(delivery.id or "")

    # --- FHIR Subscriptions (Phase 4 Interop) ---

    async def ensure_subscription(
        self,
        *,
        criteria: str,
        endpoint: str,
        reason: str,
        headers: list[str] | None = None,
    ) -> str:
        """Crée ou met à jour de façon idempotente une `Subscription` rest-hook sur HAPI FHIR."""
        header_list: list[str | None] | None = list(headers) if headers is not None else None
        existing_subs = await self._client.search(
            Subscription,
            "Subscription",
            params={"_count": _DEFAULT_PAGE_SIZE},
        )
        for sub in existing_subs:
            if (
                sub.criteria == criteria
                and sub.channel is not None
                and str(sub.channel.endpoint or "") == endpoint
            ):
                sub.status = "active"
                sub.reason = reason
                sub.channel.type = "rest-hook"
                sub.channel.payload = "application/fhir+json"
                sub.channel.header = header_list
                updated = await self._client.update(sub)
                return str(updated.id or "")

        created = await self._client.create(
            Subscription(
                status="active",
                reason=reason,
                criteria=criteria,
                channel=SubscriptionChannel(
                    type="rest-hook",
                    endpoint=endpoint,
                    payload="application/fhir+json",
                    header=header_list,
                ),
            )
        )
        return str(created.id or "")

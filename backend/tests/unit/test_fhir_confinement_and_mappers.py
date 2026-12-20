"""Tests de confinement `fhir.resources.R4B`, des mappers et de `FhirClient`."""

import ast
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import respx
from fhir.resources.R4B.coding import Coding
from fhir.resources.R4B.location import Location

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
from app.fhir.constants import BED_OPERATIONAL_STATUS_SYSTEM
from app.fhir.mappers import (
    apply_bed_status,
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
    ward_to_dto,
)
from app.schemas.bed import BedCreate
from app.schemas.blood import BloodProductCreate
from app.schemas.organization import OrganizationCreate
from app.schemas.oxygen import OxygenDeviceCreate
from app.schemas.reservation import ReservationCreate
from app.schemas.ward import WardCreate
from tests.fhir_mock import InMemoryFhirServer


def test_fhir_resources_strictly_confined_to_app_fhir_and_r4b() -> None:
    """Vérifie par analyse AST que seul `app/fhir/` importe `fhir.resources.R4B`."""
    app_root = Path(__file__).resolve().parents[2] / "app"
    fhir_root = app_root / "fhir"

    for py_file in app_root.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        is_inside_fhir = fhir_root in py_file.parents or py_file.parent == fhir_root

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("fhir.resources"):
                        assert is_inside_fhir, f"Fuite fhir.resources dans {py_file}"
                        assert alias.name.startswith("fhir.resources.R4B"), (
                            f"Import non-R4B interdit dans {py_file}: {alias.name}"
                        )
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith("fhir.resources")
            ):
                assert is_inside_fhir, f"Fuite fhir.resources dans {py_file}"
                assert node.module.startswith("fhir.resources.R4B"), (
                    f"Import non-R4B interdit dans {py_file}: {node.module}"
                )


def test_organization_and_ward_and_bed_mappers_roundtrip() -> None:
    org_res = build_organization_resource(
        OrganizationCreate(name="CHU Dakar", city="Dakar", active=True)
    )
    org_res.id = "org-1"
    org_dto = organization_to_dto(org_res)
    assert org_dto.id == "org-1"
    assert org_dto.name == "CHU Dakar"
    assert org_dto.city == "Dakar"

    ward_res = build_ward_location(WardCreate(name="Réanimation", description="Bloc A"), "org-1")
    ward_res.id = "ward-1"
    assert is_ward(ward_res)
    assert not is_bed(ward_res)
    ward_dto = ward_to_dto(ward_res)
    assert ward_dto.id == "ward-1"
    assert ward_dto.organization_fhir_id == "org-1"
    assert ward_dto.description == "Bloc A"

    bed_res = build_bed_location(
        BedCreate(name="Lit R-01", ward_id="ward-1", room_number="102", status=BedStatus.FREE),
        "org-1",
        ward_name="Réanimation",
    )
    bed_res.id = "bed-1"
    assert is_bed(bed_res)
    assert not is_ward(bed_res)
    bed_dto = bed_to_dto(bed_res)
    assert bed_dto.status == BedStatus.FREE
    assert bed_dto.room_number == "102"
    assert bed_dto.ward_id == "ward-1"
    assert bed_dto.ward_name == "Réanimation"

    # Réservation puis libération externe (sans retirer le tag métier)
    apply_bed_status(bed_res, BedStatus.RESERVED)
    assert bed_to_dto(bed_res).status == BedStatus.RESERVED
    bed_res.operationalStatus = Coding(system=BED_OPERATIONAL_STATUS_SYSTEM, code="U")
    assert bed_to_dto(bed_res).status == BedStatus.FREE


def test_oxygen_blood_and_reservation_mappers_roundtrip() -> None:
    dev = build_oxygen_device(
        OxygenDeviceCreate(
            name="Concentrateur #1",
            device_type=OxygenDeviceType.CONCENTRATOR,
            serial_number="SN-42",
            ward_id="ward-1",
            status=OxygenDeviceStatus.AVAILABLE,
            level_percent=85,
        ),
        "org-1",
        ward_name="Réanimation",
    )
    dev.id = "dev-1"
    dev_dto = oxygen_to_dto(dev)
    assert dev_dto.device_type == OxygenDeviceType.CONCENTRATOR
    assert dev_dto.level_percent == 85
    assert dev_dto.ward_name == "Réanimation"
    assert dev_dto.status == OxygenDeviceStatus.AVAILABLE

    blood = build_blood_resource(
        BloodProductCreate(
            blood_group=BloodGroup.O_NEG,
            component=BloodComponent.PACKED_RED_CELLS,
            quantity=3,
            lot_number="LOT-99",
            expiration_date=date(2027, 6, 30),
        ),
        "org-1",
    )
    blood.id = "blood-1"
    blood_dto = blood_to_dto(blood)
    assert blood_dto.blood_group == BloodGroup.O_NEG
    assert blood_dto.component == BloodComponent.PACKED_RED_CELLS
    assert blood_dto.quantity == 3
    assert blood_dto.lot_number == "LOT-99"
    assert blood_dto.expiration_date == date(2027, 6, 30)
    assert blood_dto.status == BloodProductStatus.AVAILABLE

    expires = datetime(2027, 1, 15, 12, 0, tzinfo=UTC)
    req = build_supply_request(
        ReservationCreate(
            resource_type=ReservableResourceType.BLOOD,
            target_fhir_id="blood-1",
            quantity=2,
            reserved_for="Transfert SAMU #12",
            reason="Urgence obstétrique",
            expires_at=expires,
        ),
        "org-1",
        target_label="O- (PACKED_RED_CELLS)",
    )
    req.id = "res-1"
    res_dto = reservation_to_dto(req)
    assert res_dto.resource_type == ReservableResourceType.BLOOD
    assert res_dto.target_fhir_id == "blood-1"
    assert res_dto.quantity == 2
    assert res_dto.reserved_for == "Transfert SAMU #12"
    assert res_dto.status == ReservationStatus.ACTIVE
    assert res_dto.expires_at == expires

    delivery = build_supply_delivery(res_dto, "org-1")
    assert delivery.status == "completed"
    assert delivery.basedOn is not None
    assert delivery.basedOn[0].reference == "SupplyRequest/res-1"


async def test_fhir_client_injects_meta_source_and_unrolls_pagination() -> None:
    server = InMemoryFhirServer(base_url="http://fhir.test/fhir", page_size=2)
    with respx.mock(assert_all_called=False) as mock_router:
        server.mount(mock_router)
        async with httpx.AsyncClient() as http:
            client = FhirClient(
                http_client=http,
                base_url="http://fhir.test/fhir",
                source_urn="urn:app:clinical-manager",
            )
            created_ids: list[str] = []
            for idx in range(5):
                ward = build_ward_location(WardCreate(name=f"Service {idx}"), "org-1")
                saved = await client.create(ward)
                assert saved.id is not None
                created_ids.append(saved.id)
                raw = server.get_raw("Location", saved.id)
                assert raw is not None
                assert raw["meta"]["source"] == "urn:app:clinical-manager"

            all_locations = await client.search(
                Location,
                "Location",
                params={"organization": "Organization/org-1", "_count": "2"},
                tenant_id="org-1",
            )
            assert len(all_locations) == 5
            assert {loc.id for loc in all_locations} == set(created_ids)

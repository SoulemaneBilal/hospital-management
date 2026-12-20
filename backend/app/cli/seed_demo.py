"""Script CLI idempotent de peuplement des comptes et données cliniques de démonstration."""

import argparse
import asyncio
import secrets
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.core.demo import DEMO_PROFILES
from app.core.enums import (
    AlertResourceType,
    BedStatus,
    BloodComponent,
    BloodGroup,
    NotificationSeverity,
    OxygenDeviceStatus,
    OxygenDeviceType,
    ReservableResourceType,
)
from app.core.security import hash_password
from app.fhir.client import FhirClient
from app.fhir.gateway import FhirGateway
from app.models.alert import AlertRule
from app.models.user import User
from app.schemas.bed import BedCreate
from app.schemas.blood import BloodProductCreate
from app.schemas.organization import OrganizationCreate, OrganizationOut
from app.schemas.oxygen import OxygenDeviceCreate
from app.schemas.reservation import ReservationCreate
from app.schemas.ward import WardCreate
from app.services import alert_service

FANN_ORG_NAME = "CHU National de Fann"
THIES_ORG_NAME = "Hôpital Régional de Thiès"


async def wait_for_fhir(
    http_client: httpx.AsyncClient,
    base_url: str,
    *,
    timeout_seconds: int = 90,
) -> bool:
    """Attend que HAPI FHIR réponde HTTP 200 sur `/metadata`."""
    metadata_url = f"{base_url.rstrip('/')}/metadata"
    deadline = asyncio.get_running_loop().time() + timeout_seconds
    while asyncio.get_running_loop().time() < deadline:
        try:
            resp = await http_client.get(metadata_url, timeout=3.0)
            if resp.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        await asyncio.sleep(2.0)
    return False


async def _ensure_org(
    gateway: FhirGateway,
    existing_by_name: dict[str, OrganizationOut],
    *,
    name: str,
    city: str,
) -> OrganizationOut:
    found = existing_by_name.get(name)
    if found is not None:
        return found
    created = await gateway.create_organization(OrganizationCreate(name=name, city=city))
    existing_by_name[name] = created
    return created


async def _seed_fann_clinical_data(gateway: FhirGateway, org_id: str) -> None:
    if await gateway.list_wards(org_id):
        return

    ward_rea = await gateway.create_ward(
        org_id,
        WardCreate(
            name="Réanimation Polyvalente",
            description="Soins intensifs adultes — Bâtiment A",
        ),
    )
    ward_urg = await gateway.create_ward(
        org_id,
        WardCreate(
            name="Urgences Adultes",
            description="Accueil et déchocage 24h/24",
        ),
    )
    ward_mat = await gateway.create_ward(
        org_id,
        WardCreate(
            name="Maternité & Néonatologie",
            description="Suites de couches et soins néonataux",
        ),
    )

    bed_specs = [
        ("Lit Réa-01", ward_rea, "A-101", BedStatus.OCCUPIED),
        ("Lit Réa-02", ward_rea, "A-102", BedStatus.OCCUPIED),
        ("Lit Réa-03", ward_rea, "A-103", BedStatus.FREE),
        ("Lit Réa-04", ward_rea, "A-104", BedStatus.FREE),
        ("Lit Urg-01", ward_urg, "U-01", BedStatus.FREE),
        ("Lit Urg-02", ward_urg, "U-02", BedStatus.CLEANING),
        ("Lit Urg-03", ward_urg, "U-03", BedStatus.OCCUPIED),
        ("Lit Urg-04", ward_urg, "U-04", BedStatus.CLOSED),
        ("Lit Mat-01", ward_mat, "M-201", BedStatus.FREE),
        ("Lit Mat-02", ward_mat, "M-202", BedStatus.FREE),
    ]
    created_beds = {}
    for name, ward, room, bed_status in bed_specs:
        created = await gateway.create_bed(
            org_id,
            BedCreate(name=name, ward_id=ward.id, room_number=room, status=bed_status),
            ward_name=ward.name,
        )
        created_beds[name] = created

    # Réservation temporaire active sur Lit Réa-04
    rea_04 = created_beds["Lit Réa-04"]
    await gateway.update_bed_status(org_id, rea_04.id, BedStatus.RESERVED)
    await gateway.create_reservation(
        org_id,
        ReservationCreate(
            resource_type=ReservableResourceType.BED,
            target_fhir_id=rea_04.id,
            quantity=1,
            reserved_for="Transfert SAMU — Polytraumatisé",
            reason="Arrivée ambulance prévue sous 45 min",
            expires_at=datetime.now(UTC) + timedelta(hours=6),
        ),
        target_label=rea_04.name,
    )

    oxygen_specs = [
        (
            "Respirateur Dräger Evita #1",
            OxygenDeviceType.VENTILATOR,
            "DRG-2025-001",
            ward_rea,
            OxygenDeviceStatus.IN_USE,
            95,
        ),
        (
            "Respirateur Hamilton #2",
            OxygenDeviceType.VENTILATOR,
            "HAM-2025-014",
            ward_rea,
            OxygenDeviceStatus.AVAILABLE,
            100,
        ),
        (
            "Concentrateur O2 Urgences #1",
            OxygenDeviceType.CONCENTRATOR,
            "CON-2024-088",
            ward_urg,
            OxygenDeviceStatus.AVAILABLE,
            88,
        ),
        (
            "Bouteille O2 Transport #14",
            OxygenDeviceType.CYLINDER,
            "CYL-14",
            ward_urg,
            OxygenDeviceStatus.AVAILABLE,
            35,
        ),
        (
            "Concentrateur Maternité #3",
            OxygenDeviceType.CONCENTRATOR,
            "CON-2024-103",
            ward_mat,
            OxygenDeviceStatus.MAINTENANCE,
            20,
        ),
    ]
    for name, dev_type, serial, ward, dev_status, level in oxygen_specs:
        await gateway.create_oxygen(
            org_id,
            OxygenDeviceCreate(
                name=name,
                device_type=dev_type,
                serial_number=serial,
                ward_id=ward.id,
                status=dev_status,
                level_percent=level,
            ),
            ward_name=ward.name,
        )

    today = date.today()
    blood_specs = [
        (
            BloodGroup.O_NEG,
            BloodComponent.PACKED_RED_CELLS,
            2,
            "LOT-FANN-ON-01",
            today + timedelta(days=4),
        ),
        (
            BloodGroup.O_POS,
            BloodComponent.PACKED_RED_CELLS,
            8,
            "LOT-FANN-OP-02",
            today + timedelta(days=25),
        ),
        (
            BloodGroup.A_POS,
            BloodComponent.PACKED_RED_CELLS,
            5,
            "LOT-FANN-AP-03",
            today + timedelta(days=18),
        ),
        (BloodGroup.B_NEG, BloodComponent.PLASMA, 3, "LOT-FANN-BN-04", today + timedelta(days=60)),
        (
            BloodGroup.AB_POS,
            BloodComponent.PLATELETS,
            2,
            "LOT-FANN-ABP-05",
            today + timedelta(days=3),
        ),
    ]
    for group, component, qty, lot, exp in blood_specs:
        await gateway.create_blood(
            org_id,
            BloodProductCreate(
                blood_group=group,
                component=component,
                quantity=qty,
                lot_number=lot,
                expiration_date=exp,
            ),
        )


async def _seed_thies_clinical_data(gateway: FhirGateway, org_id: str) -> None:
    if await gateway.list_wards(org_id):
        return

    ward = await gateway.create_ward(
        org_id,
        WardCreate(name="Médecine Interne", description="Pavillon Principal"),
    )
    for name, room, bed_status in (
        ("Lit MI-01", "T-01", BedStatus.FREE),
        ("Lit MI-02", "T-02", BedStatus.FREE),
        ("Lit MI-03", "T-03", BedStatus.OCCUPIED),
    ):
        await gateway.create_bed(
            org_id,
            BedCreate(name=name, ward_id=ward.id, room_number=room, status=bed_status),
            ward_name=ward.name,
        )

    await gateway.create_oxygen(
        org_id,
        OxygenDeviceCreate(
            name="Concentrateur Thiès #1",
            device_type=OxygenDeviceType.CONCENTRATOR,
            serial_number="TH-CON-01",
            ward_id=ward.id,
            status=OxygenDeviceStatus.AVAILABLE,
            level_percent=92,
        ),
        ward_name=ward.name,
    )
    await gateway.create_oxygen(
        org_id,
        OxygenDeviceCreate(
            name="Bouteille Thiès #2",
            device_type=OxygenDeviceType.CYLINDER,
            serial_number="TH-CYL-02",
            ward_id=ward.id,
            status=OxygenDeviceStatus.IN_USE,
            level_percent=50,
        ),
        ward_name=ward.name,
    )

    today = date.today()
    await gateway.create_blood(
        org_id,
        BloodProductCreate(
            blood_group=BloodGroup.O_POS,
            component=BloodComponent.PACKED_RED_CELLS,
            quantity=6,
            lot_number="LOT-THIES-OP-01",
            expiration_date=today + timedelta(days=20),
        ),
    )
    await gateway.create_blood(
        org_id,
        BloodProductCreate(
            blood_group=BloodGroup.A_NEG,
            component=BloodComponent.PACKED_RED_CELLS,
            quantity=2,
            lot_number="LOT-THIES-AN-02",
            expiration_date=today + timedelta(days=12),
        ),
    )


async def seed_demo_environment(
    db: AsyncSession,
    gateway: FhirGateway,
    *,
    password: str | None = None,
) -> dict[str, str]:
    """Peuple de façon idempotente 2 établissements FHIR, leurs ressources et 5 comptes démo."""
    existing_orgs = {org.name: org for org in await gateway.list_organizations()}
    fann_org = await _ensure_org(gateway, existing_orgs, name=FANN_ORG_NAME, city="Dakar")
    thies_org = await _ensure_org(gateway, existing_orgs, name=THIES_ORG_NAME, city="Thiès")

    await _seed_fann_clinical_data(gateway, fann_org.id)
    await _seed_thies_clinical_data(gateway, thies_org.id)

    org_map: dict[str | None, str | None] = {
        "fann": fann_org.id,
        "thies": thies_org.id,
        None: None,
    }

    for spec in DEMO_PROFILES:
        target_org_id = org_map[spec.hospital_key]
        stmt = select(User).where(User.email == spec.email)
        existing_user = (await db.execute(stmt)).scalar_one_or_none()
        if existing_user is None:
            raw_secret = password if password else secrets.token_urlsafe(24)
            db.add(
                User(
                    email=spec.email,
                    hashed_password=hash_password(raw_secret),
                    full_name=spec.full_name,
                    role=spec.role,
                    organization_fhir_id=target_org_id,
                    is_active=True,
                )
            )
        else:
            existing_user.organization_fhir_id = target_org_id
            existing_user.full_name = spec.full_name
            existing_user.role = spec.role
            existing_user.is_active = True

    await db.commit()

    # Règles d'alerte initiales sur CHU Fann (si aucune règle existante)
    existing_rules_stmt = select(AlertRule.id).where(AlertRule.organization_fhir_id == fann_org.id)
    if (await db.execute(existing_rules_stmt)).first() is None:
        db.add_all(
            [
                AlertRule(
                    organization_fhir_id=fann_org.id,
                    resource_type=AlertResourceType.BLOOD,
                    filter_key="blood_group",
                    filter_value="O-",
                    min_available=3,
                    severity=NotificationSeverity.CRITICAL,
                    is_active=True,
                ),
                AlertRule(
                    organization_fhir_id=fann_org.id,
                    resource_type=AlertResourceType.BED,
                    filter_key=None,
                    filter_value=None,
                    min_available=3,
                    severity=NotificationSeverity.WARNING,
                    is_active=True,
                ),
            ]
        )
        await db.commit()

    await alert_service.evaluate_alerts_for_resource(
        gateway,
        db,
        tenant_id=fann_org.id,
        resource_type=AlertResourceType.BLOOD,
    )
    await alert_service.evaluate_alerts_for_resource(
        gateway,
        db,
        tenant_id=fann_org.id,
        resource_type=AlertResourceType.BED,
    )

    return {"fann": fann_org.id, "thies": thies_org.id}


async def _run(settings: Settings, *, wait_timeout: int, password: str | None) -> None:
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as http_client:
        ready = await wait_for_fhir(
            http_client,
            settings.fhir_base_url,
            timeout_seconds=wait_timeout,
        )
        if not ready:
            print(
                f"Avertissement : HAPI FHIR ({settings.fhir_base_url}) indisponible, "
                "seed démo ignoré."
            )
            return

        gateway = FhirGateway(
            FhirClient(
                http_client=http_client,
                base_url=settings.fhir_base_url,
                source_urn=settings.fhir_source_urn,
            )
        )
        session_factory = get_session_factory()
        async with session_factory() as session:
            orgs = await seed_demo_environment(session, gateway, password=password)
            print(
                f"Seed démo prêt : CHU Fann ({orgs['fann']}), "
                f"Hôpital Thiès ({orgs['thies']}), 5 comptes démo actifs."
            )


def main() -> None:
    """Point d'entrée CLI."""
    parser = argparse.ArgumentParser(
        description="Peuple de façon idempotente les comptes et données cliniques de démo.",
    )
    parser.add_argument(
        "--wait-timeout",
        type=int,
        default=90,
        help="Délai max d'attente de HAPI FHIR en secondes (défaut : 90)",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Mot de passe optionnel pour les comptes démo nouvellement créés",
    )
    args = parser.parse_args()
    asyncio.run(_run(get_settings(), wait_timeout=args.wait_timeout, password=args.password))


if __name__ == "__main__":
    main()

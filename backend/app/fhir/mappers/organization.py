"""Mapper FHIR R4B `Organization` <-> DTO `OrganizationOut`."""

from fhir.resources.R4B.address import Address
from fhir.resources.R4B.organization import Organization

from app.schemas.organization import OrganizationCreate, OrganizationOut, OrganizationUpdate


def build_organization_resource(payload: OrganizationCreate) -> Organization:
    """Construit une ressource FHIR `Organization` à partir d'un DTO de création."""
    addresses = (
        [Address(city=payload.city.strip())] if payload.city and payload.city.strip() else None
    )
    return Organization(
        name=payload.name.strip(),
        active=payload.active,
        address=addresses,
    )


def update_organization_resource(
    existing: Organization,
    payload: OrganizationUpdate,
) -> Organization:
    """Applique une mise à jour partielle sur une ressource FHIR `Organization`."""
    if payload.name is not None:
        existing.name = payload.name.strip()
    if payload.active is not None:
        existing.active = payload.active
    if payload.city is not None:
        city = payload.city.strip()
        existing.address = [Address(city=city)] if city else None
    return existing


def organization_to_dto(org: Organization) -> OrganizationOut:
    """Convertit une ressource FHIR `Organization` en DTO métier `OrganizationOut`."""
    city: str | None = None
    if org.address:
        first_city = org.address[0].city
        city = str(first_city) if first_city else None

    return OrganizationOut(
        id=str(org.id or ""),
        name=str(org.name or ""),
        active=bool(org.active) if org.active is not None else True,
        city=city,
    )

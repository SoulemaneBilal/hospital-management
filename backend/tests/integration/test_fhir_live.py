"""Test d'intégration smoke contre une instance HAPI FHIR R4 réelle."""

import httpx
import pytest

from app.core.config import get_settings
from app.fhir.client import FhirClient
from app.fhir.gateway import FhirGateway
from app.schemas.organization import OrganizationCreate


@pytest.mark.integration
async def test_hapi_fhir_live_organization_roundtrip() -> None:
    """Crée et relit une Organization sur le serveur HAPI FHIR configuré."""
    settings = get_settings()
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as http_client:
        client = FhirClient(
            http_client=http_client,
            base_url=settings.fhir_base_url,
            source_urn=settings.fhir_source_urn,
        )
        gateway = FhirGateway(client)
        created = await gateway.create_organization(
            OrganizationCreate(name="Integration Test Hospital", city="Dakar")
        )
        assert created.id
        fetched = await gateway.get_organization(created.id)
        assert fetched.name == "Integration Test Hospital"

"""Schémas DTO pour la synthèse temps réel du tableau de bord."""

from pydantic import BaseModel


class BedSummary(BaseModel):
    """Compteurs agrégés des lits."""

    total: int
    by_status: dict[str, int]


class OxygenSummary(BaseModel):
    """Compteurs agrégés des équipements d'oxygène."""

    total: int
    by_status: dict[str, int]
    by_type: dict[str, int]


class BloodSummary(BaseModel):
    """Compteurs agrégés des unités sanguines."""

    total_units: int
    available_units: int
    available_by_group: dict[str, int]


class DashboardSummaryOut(BaseModel):
    """Synthèse consolidée d'un établissement (optionnellement filtrée par service)."""

    organization_fhir_id: str
    ward_id: str | None = None
    beds: BedSummary
    oxygen: OxygenSummary
    blood: BloodSummary
    active_reservations: int
    unread_notifications: int

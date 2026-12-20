"""Schémas DTO métier pour les réservations temporaires (SupplyRequest / SupplyDelivery)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import ReservableResourceType, ReservationStatus


class ReservationCreate(BaseModel):
    """Payload de création d'une réservation temporaire de ressource critique."""

    resource_type: ReservableResourceType
    target_fhir_id: str = Field(min_length=1, max_length=128)
    quantity: int = Field(default=1, ge=1)
    reserved_for: str = Field(min_length=1, max_length=255)
    reason: str | None = Field(default=None, max_length=500)
    expires_at: datetime | None = None


class ReservationOut(BaseModel):
    """Représentation métier d'une réservation temporaire."""

    id: str
    organization_fhir_id: str
    resource_type: ReservableResourceType
    target_fhir_id: str
    target_label: str | None = None
    quantity: int
    reserved_for: str
    reason: str | None = None
    status: ReservationStatus
    expires_at: datetime | None = None

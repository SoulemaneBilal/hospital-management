"""Schémas DTO métier pour les produits sanguins (BiologicallyDerivedProduct)."""

from datetime import date

from pydantic import BaseModel, Field

from app.core.enums import BloodComponent, BloodGroup, BloodProductStatus


class BloodProductCreate(BaseModel):
    """Payload de création d'une poche ou d'un lot sanguin."""

    blood_group: BloodGroup
    component: BloodComponent = BloodComponent.PACKED_RED_CELLS
    quantity: int = Field(default=1, ge=1)
    lot_number: str | None = Field(default=None, max_length=128)
    status: BloodProductStatus = BloodProductStatus.AVAILABLE
    expiration_date: date | None = None


class BloodProductUpdate(BaseModel):
    """Payload de mise à jour partielle d'un produit sanguin."""

    blood_group: BloodGroup | None = None
    component: BloodComponent | None = None
    quantity: int | None = Field(default=None, ge=0)
    lot_number: str | None = Field(default=None, max_length=128)
    expiration_date: date | None = None


class BloodStatusUpdate(BaseModel):
    """Payload de changement rapide de statut et/ou de quantité d'un produit sanguin."""

    status: BloodProductStatus
    quantity: int | None = Field(default=None, ge=0)


class BloodProductOut(BaseModel):
    """Représentation métier d'un produit sanguin."""

    id: str
    organization_fhir_id: str
    blood_group: BloodGroup
    component: BloodComponent
    status: BloodProductStatus
    quantity: int
    lot_number: str | None = None
    expiration_date: date | None = None

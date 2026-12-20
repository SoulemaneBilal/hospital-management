"""Schémas DTO pour les règles d'alerte, notifications in-app et webhooks FHIR."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.enums import (
    AlertResourceType,
    BloodComponent,
    BloodGroup,
    NotificationSeverity,
    OxygenDeviceType,
)

_ALLOWED_FILTERS: dict[AlertResourceType, set[str]] = {
    AlertResourceType.BED: {"ward_id"},
    AlertResourceType.OXYGEN: {"device_type", "ward_id"},
    AlertResourceType.BLOOD: {"blood_group", "component"},
}


class AlertRuleCreate(BaseModel):
    """Payload de création d'une règle de seuil critique."""

    resource_type: AlertResourceType
    filter_key: str | None = Field(default=None, max_length=64)
    filter_value: str | None = Field(default=None, max_length=128)
    min_available: int = Field(ge=1)
    severity: NotificationSeverity = NotificationSeverity.WARNING
    is_active: bool = True

    @model_validator(mode="after")
    def validate_filter_pair(self) -> "AlertRuleCreate":
        key = self.filter_key.strip() if self.filter_key else None
        val = self.filter_value.strip() if self.filter_value else None
        self.filter_key = key or None
        self.filter_value = val or None

        if (self.filter_key is None) != (self.filter_value is None):
            raise ValueError(
                "filter_key et filter_value doivent être renseignés ensemble ou tous deux absents"
            )
        if self.filter_key is None or self.filter_value is None:
            return self

        allowed = _ALLOWED_FILTERS[self.resource_type]
        if self.filter_key not in allowed:
            raise ValueError(
                f"filter_key '{self.filter_key}' invalide pour {self.resource_type.value} "
                f"(autorisés : {', '.join(sorted(allowed))})"
            )

        if self.filter_key == "device_type":
            OxygenDeviceType(self.filter_value)
        elif self.filter_key == "blood_group":
            BloodGroup(self.filter_value)
        elif self.filter_key == "component":
            BloodComponent(self.filter_value)

        return self


class AlertRuleUpdate(BaseModel):
    """Payload de mise à jour partielle d'une règle d'alerte."""

    min_available: int | None = Field(default=None, ge=1)
    severity: NotificationSeverity | None = None
    is_active: bool | None = None


class AlertRuleOut(BaseModel):
    """Représentation métier d'une règle d'alerte."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_fhir_id: str
    resource_type: AlertResourceType
    filter_key: str | None = None
    filter_value: str | None = None
    min_available: int
    severity: NotificationSeverity
    is_active: bool
    created_at: datetime
    updated_at: datetime


class NotificationOut(BaseModel):
    """Représentation métier d'une notification in-app."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_fhir_id: str
    alert_rule_id: uuid.UUID | None = None
    resource_type: AlertResourceType
    severity: NotificationSeverity
    title: str
    message: str
    is_read: bool
    acknowledged_at: datetime | None = None
    acknowledged_by_user_id: uuid.UUID | None = None
    created_at: datetime


class WebhookProcessResult(BaseModel):
    """Réponse structurée du webhook interne HAPI FHIR."""

    status: str
    processed: int = 0
    ignored: int = 0
    reason: str | None = None

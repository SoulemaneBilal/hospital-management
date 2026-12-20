"""Modèles SQLAlchemy pour les règles d'alerte et notifications in-app."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import AlertResourceType, NotificationSeverity


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AlertRule(Base):
    """Règle de seuil critique configurée par établissement et type de ressource."""

    __tablename__ = "alert_rules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_fhir_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    resource_type: Mapped[AlertResourceType] = mapped_column(
        Enum(AlertResourceType, name="alert_resource_type_enum", native_enum=False),
        nullable=False,
    )
    filter_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    filter_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    min_available: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[NotificationSeverity] = mapped_column(
        Enum(NotificationSeverity, name="notification_severity_enum", native_enum=False),
        default=NotificationSeverity.WARNING,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        onupdate=_utcnow,
        nullable=False,
    )


class InAppNotification(Base):
    """Notification d'alerte affichée dans l'interface utilisateur."""

    __tablename__ = "in_app_notifications"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_fhir_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    alert_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alert_rules.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    resource_type: Mapped[AlertResourceType] = mapped_column(
        Enum(AlertResourceType, name="alert_resource_type_enum", native_enum=False),
        nullable=False,
    )
    severity: Mapped[NotificationSeverity] = mapped_column(
        Enum(NotificationSeverity, name="notification_severity_enum", native_enum=False),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        nullable=False,
    )

"""Énumérations métier partagées."""

from enum import StrEnum


class Role(StrEnum):
    """Rôles RBAC de la plateforme."""

    PLATFORM_ADMIN = "PLATFORM_ADMIN"
    HOSPITAL_ADMIN = "HOSPITAL_ADMIN"
    STAFF_MANAGER = "STAFF_MANAGER"
    EXTERNAL_READER = "EXTERNAL_READER"


class ResourceType(StrEnum):
    """Types de ressources journalisés dans les logs d'audit."""

    BED = "BED"
    OXYGEN = "OXYGEN"
    BLOOD = "BLOOD"
    RESERVATION = "RESERVATION"
    WARD = "WARD"
    ORGANIZATION = "ORGANIZATION"
    USER = "USER"
    ALERT_RULE = "ALERT_RULE"


class AlertResourceType(StrEnum):
    """Types de ressources couverts par les règles d'alerte de seuil."""

    BED = "BED"
    OXYGEN = "OXYGEN"
    BLOOD = "BLOOD"


class NotificationSeverity(StrEnum):
    """Niveaux de sévérité des alertes et notifications in-app."""

    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

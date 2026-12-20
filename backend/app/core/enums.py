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


class BedStatus(StrEnum):
    """Statuts opérationnels métier d'un lit."""

    FREE = "FREE"
    OCCUPIED = "OCCUPIED"
    CLEANING = "CLEANING"
    CLOSED = "CLOSED"
    RESERVED = "RESERVED"


class OxygenDeviceType(StrEnum):
    """Catégories d'équipements d'oxygénothérapie."""

    CONCENTRATOR = "CONCENTRATOR"
    CYLINDER = "CYLINDER"
    VENTILATOR = "VENTILATOR"


class OxygenDeviceStatus(StrEnum):
    """Statuts métier d'un équipement d'oxygène."""

    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    RESERVED = "RESERVED"
    MAINTENANCE = "MAINTENANCE"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"


class BloodGroup(StrEnum):
    """Groupes sanguins ABO / Rhésus."""

    O_NEG = "O-"
    O_POS = "O+"
    A_NEG = "A-"
    A_POS = "A+"
    B_NEG = "B-"
    B_POS = "B+"
    AB_NEG = "AB-"
    AB_POS = "AB+"


class BloodComponent(StrEnum):
    """Types de produits sanguins labiles."""

    WHOLE_BLOOD = "WHOLE_BLOOD"
    PACKED_RED_CELLS = "PACKED_RED_CELLS"
    PLASMA = "PLASMA"
    PLATELETS = "PLATELETS"


class BloodProductStatus(StrEnum):
    """Statuts métier d'une poche ou d'un lot sanguin."""

    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    DISTRIBUTED = "DISTRIBUTED"
    EXPIRED = "EXPIRED"


class ReservableResourceType(StrEnum):
    """Types de ressources pouvant faire l'objet d'une réservation temporaire."""

    BED = "BED"
    OXYGEN = "OXYGEN"
    BLOOD = "BLOOD"


class ReservationStatus(StrEnum):
    """Cycle de vie d'une réservation temporaire."""

    ACTIVE = "ACTIVE"
    FULFILLED = "FULFILLED"
    CANCELLED = "CANCELLED"


class WsEventType(StrEnum):
    """Types d'événements temps réel diffusés sur `/ws/{organization_id}`."""

    CONNECTED = "CONNECTED"
    WARD_CREATED = "WARD_CREATED"
    WARD_UPDATED = "WARD_UPDATED"
    WARD_DELETED = "WARD_DELETED"
    BED_CREATED = "BED_CREATED"
    BED_UPDATED = "BED_UPDATED"
    BED_DELETED = "BED_DELETED"
    OXYGEN_CREATED = "OXYGEN_CREATED"
    OXYGEN_UPDATED = "OXYGEN_UPDATED"
    OXYGEN_DELETED = "OXYGEN_DELETED"
    BLOOD_CREATED = "BLOOD_CREATED"
    BLOOD_UPDATED = "BLOOD_UPDATED"
    BLOOD_DELETED = "BLOOD_DELETED"
    RESERVATION_CREATED = "RESERVATION_CREATED"
    RESERVATION_UPDATED = "RESERVATION_UPDATED"
    NOTIFICATION_CREATED = "NOTIFICATION_CREATED"
    NOTIFICATION_UPDATED = "NOTIFICATION_UPDATED"
    RESOURCE_DELETED = "RESOURCE_DELETED"

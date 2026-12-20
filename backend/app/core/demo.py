"""Catalogue canonique des profils de démonstration (mode démo local uniquement)."""

from dataclasses import dataclass

from app.core.enums import Role


@dataclass(frozen=True)
class DemoProfileSpec:
    """Spécification d'un compte de démonstration cliquable en 1 clic."""

    email: str
    full_name: str
    role: Role
    hospital_key: str | None
    organization_label: str
    description: str


DEMO_PROFILES: tuple[DemoProfileSpec, ...] = (
    DemoProfileSpec(
        email="platform.admin@demo-hms.org",
        full_name="Supervision Nationale — Admin Plateforme",
        role=Role.PLATFORM_ADMIN,
        hospital_key=None,
        organization_label="Tous les établissements (Fann & Thiès)",
        description="Vue multi-hôpitaux, bascule d'établissement et administration globale",
    ),
    DemoProfileSpec(
        email="admin.fann@demo-hms.org",
        full_name="Dr. Aminata Diallo",
        role=Role.HOSPITAL_ADMIN,
        hospital_key="fann",
        organization_label="CHU National de Fann",
        description="Administration services, parc lits/oxygène, règles d'alerte, comptes & audit",
    ),
    DemoProfileSpec(
        email="cadre.fann@demo-hms.org",
        full_name="Moussa Ndiaye (Cadre Réa)",
        role=Role.STAFF_MANAGER,
        hospital_key="fann",
        organization_label="CHU National de Fann",
        description="Opérations terrain : statuts 1-clic, banque de sang, réservations & alertes",
    ),
    DemoProfileSpec(
        email="lecteur.fann@demo-hms.org",
        full_name="Régulation SAMU / SIH Externe",
        role=Role.EXTERNAL_READER,
        hospital_key="fann",
        organization_label="CHU National de Fann",
        description="Consultation temps réel en lecture seule stricte",
    ),
    DemoProfileSpec(
        email="admin.thies@demo-hms.org",
        full_name="Dr. Ibrahima Sow",
        role=Role.HOSPITAL_ADMIN,
        hospital_key="thies",
        organization_label="Hôpital Régional de Thiès",
        description="Second établissement indépendant (démonstration isolation multi-tenant)",
    ),
)

DEMO_PROFILE_BY_EMAIL: dict[str, DemoProfileSpec] = {spec.email: spec for spec in DEMO_PROFILES}

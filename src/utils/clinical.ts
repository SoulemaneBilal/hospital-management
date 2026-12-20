import type {
  AlertResourceType,
  BedStatus,
  BloodComponent,
  BloodGroup,
  BloodProductStatus,
  NotificationSeverity,
  OxygenDeviceStatus,
  OxygenDeviceType,
  ReservableResourceType,
  ReservationStatus,
  Role,
} from "../types/api";

export const BLOOD_EXPIRY_WARNING_DAYS = 7;

export const ROLE_LABELS: Record<Role, string> = {
  PLATFORM_ADMIN: "Admin Plateforme",
  HOSPITAL_ADMIN: "Admin Établissement",
  STAFF_MANAGER: "Personnel Soignant",
  EXTERNAL_READER: "Lecteur Externe",
};

export const BED_STATUS_ORDER: BedStatus[] = [
  "FREE",
  "OCCUPIED",
  "CLEANING",
  "RESERVED",
  "CLOSED",
];

export const BED_STATUS_LABELS: Record<BedStatus, string> = {
  FREE: "Libre",
  OCCUPIED: "Occupé",
  CLEANING: "Nettoyage",
  RESERVED: "Réservé",
  CLOSED: "Fermé",
};

export const BED_STATUS_TEXT_STYLES: Record<BedStatus, string> = {
  FREE: "text-emerald-700 dark:text-emerald-400",
  OCCUPIED: "text-blue-700 dark:text-blue-400",
  CLEANING: "text-amber-700 dark:text-amber-400",
  RESERVED: "text-amber-700 dark:text-amber-400",
  CLOSED: "text-rose-700 dark:text-rose-400",
};

export const BED_STATUS_BAR_STYLES: Record<BedStatus, string> = {
  FREE: "bg-emerald-600 dark:bg-emerald-500",
  OCCUPIED: "bg-blue-600 dark:bg-blue-500",
  CLEANING: "bg-amber-500 dark:bg-amber-400",
  RESERVED: "bg-amber-600 dark:bg-amber-500",
  CLOSED: "bg-rose-600 dark:bg-rose-500",
};

export const OXYGEN_TYPE_ORDER: OxygenDeviceType[] = [
  "CONCENTRATOR",
  "CYLINDER",
  "VENTILATOR",
];

export const OXYGEN_TYPE_LABELS: Record<OxygenDeviceType, string> = {
  CONCENTRATOR: "Concentrateur",
  CYLINDER: "Bouteille O₂",
  VENTILATOR: "Ventilateur",
};

export const OXYGEN_STATUS_ORDER: OxygenDeviceStatus[] = [
  "AVAILABLE",
  "IN_USE",
  "RESERVED",
  "MAINTENANCE",
  "OUT_OF_SERVICE",
];

export const OXYGEN_STATUS_LABELS: Record<OxygenDeviceStatus, string> = {
  AVAILABLE: "Disponible",
  IN_USE: "En cours d'utilisation",
  RESERVED: "Réservé",
  MAINTENANCE: "Maintenance",
  OUT_OF_SERVICE: "Hors service",
};

export const OXYGEN_STATUS_SHORT_LABELS: Record<OxygenDeviceStatus, string> = {
  AVAILABLE: "Disponible",
  IN_USE: "Utilisé",
  RESERVED: "Réservé",
  MAINTENANCE: "Maintenance",
  OUT_OF_SERVICE: "Hors service",
};

export const OXYGEN_STATUS_TEXT_STYLES: Record<OxygenDeviceStatus, string> = {
  AVAILABLE: "text-emerald-700 dark:text-emerald-400",
  IN_USE: "text-blue-700 dark:text-blue-400",
  RESERVED: "text-amber-700 dark:text-amber-400",
  MAINTENANCE: "text-amber-700 dark:text-amber-400",
  OUT_OF_SERVICE: "text-rose-700 dark:text-rose-400",
};

export const BLOOD_GROUP_ORDER: BloodGroup[] = [
  "O-",
  "O+",
  "A-",
  "A+",
  "B-",
  "B+",
  "AB-",
  "AB+",
];

export const BLOOD_COMPONENT_ORDER: BloodComponent[] = [
  "PACKED_RED_CELLS",
  "WHOLE_BLOOD",
  "PLASMA",
  "PLATELETS",
];

export const BLOOD_COMPONENT_LABELS: Record<BloodComponent, string> = {
  WHOLE_BLOOD: "Sang total",
  PACKED_RED_CELLS: "Concentré érythrocytaire (CGR)",
  PLASMA: "Plasma frais (PFC)",
  PLATELETS: "Concentré plaquettaire",
};

export const BLOOD_COMPONENT_SHORT: Record<BloodComponent, string> = {
  WHOLE_BLOOD: "Sang total",
  PACKED_RED_CELLS: "CGR",
  PLASMA: "Plasma",
  PLATELETS: "Plaquettes",
};

export const BLOOD_STATUS_ORDER: BloodProductStatus[] = [
  "AVAILABLE",
  "RESERVED",
  "DISTRIBUTED",
  "EXPIRED",
];

export const BLOOD_STATUS_LABELS: Record<BloodProductStatus, string> = {
  AVAILABLE: "Disponible",
  RESERVED: "Réservé",
  DISTRIBUTED: "Distribué",
  EXPIRED: "Expiré",
};

export const BLOOD_STATUS_TEXT_STYLES: Record<BloodProductStatus, string> = {
  AVAILABLE: "text-emerald-700 dark:text-emerald-400",
  RESERVED: "text-amber-700 dark:text-amber-400",
  DISTRIBUTED: "text-blue-700 dark:text-blue-400",
  EXPIRED: "text-rose-700 dark:text-rose-400",
};

export const RESERVATION_STATUS_LABELS: Record<ReservationStatus, string> = {
  ACTIVE: "Active",
  FULFILLED: "Confirmée",
  CANCELLED: "Annulée",
};

export const RESERVATION_STATUS_TEXT_STYLES: Record<ReservationStatus, string> =
  {
    ACTIVE: "text-blue-700 dark:text-blue-400",
    FULFILLED: "text-emerald-700 dark:text-emerald-400",
    CANCELLED: "text-slate-500 dark:text-slate-400",
  };

export const RESOURCE_TYPE_LABELS: Record<
  ReservableResourceType | AlertResourceType,
  string
> = {
  BED: "Lit",
  OXYGEN: "Oxygène",
  BLOOD: "Sang",
};

export const SEVERITY_LABELS: Record<NotificationSeverity, string> = {
  WARNING: "Avertissement",
  CRITICAL: "Critique",
};

export type BloodExpirationState = "none" | "valid" | "expiring_soon" | "expired";

export interface BloodExpirationInfo {
  state: BloodExpirationState;
  daysRemaining: number | null;
  label: string;
}

export function evaluateBloodExpiration(
  expirationDate?: string | null,
  warningDays: number = BLOOD_EXPIRY_WARNING_DAYS
): BloodExpirationInfo {
  if (!expirationDate) {
    return { state: "none", daysRemaining: null, label: "Non renseignée" };
  }

  const parsed = new Date(`${expirationDate}T23:59:59`);
  if (Number.isNaN(parsed.getTime())) {
    return { state: "none", daysRemaining: null, label: expirationDate };
  }

  const now = new Date();
  const todayStart = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate()
  ).getTime();
  const targetStart = new Date(
    parsed.getFullYear(),
    parsed.getMonth(),
    parsed.getDate()
  ).getTime();
  const diffDays = Math.round((targetStart - todayStart) / 86_400_000);

  if (diffDays < 0) {
    return {
      state: "expired",
      daysRemaining: diffDays,
      label: `Expiré (${formatDate(expirationDate)})`,
    };
  }
  if (diffDays === 0) {
    return {
      state: "expiring_soon",
      daysRemaining: 0,
      label: `Expire aujourd'hui (${formatDate(expirationDate)})`,
    };
  }
  if (diffDays <= warningDays) {
    return {
      state: "expiring_soon",
      daysRemaining: diffDays,
      label: `J-${diffDays} (${formatDate(expirationDate)})`,
    };
  }
  return {
    state: "valid",
    daysRemaining: diffDays,
    label: formatDate(expirationDate),
  };
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(d.getTime())) return value;
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(d);
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(d);
}

export function formatRelativeTime(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  const diffSec = Math.round((Date.now() - d.getTime()) / 1000);
  if (diffSec < 60) return "À l'instant";
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `Il y a ${diffMin} min`;
  const diffHours = Math.round(diffMin / 60);
  if (diffHours < 24) return `Il y a ${diffHours} h`;
  return formatDateTime(value);
}

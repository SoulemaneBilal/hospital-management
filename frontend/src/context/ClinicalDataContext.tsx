import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api, ApiError } from "../services/api";
import {
  useResourceWebSocket,
  type WsConnectionStatus,
} from "../hooks/useResourceWebSocket";
import { useAuth } from "./AuthContext";
import { useToast } from "./ToastContext";
import type {
  AlertRuleOut,
  BedOut,
  BloodProductOut,
  DashboardSummaryOut,
  NotificationOut,
  OxygenDeviceOut,
  ReservationOut,
  WardOut,
  WsEvent,
} from "../types/api";

interface ClinicalDataContextValue {
  wsStatus: WsConnectionStatus;
  summary: DashboardSummaryOut | null;
  summaryWardId: string | null;
  setSummaryWardId: (wardId: string | null) => void;
  wards: WardOut[];
  beds: BedOut[];
  oxygen: OxygenDeviceOut[];
  blood: BloodProductOut[];
  reservations: ReservationOut[];
  notifications: NotificationOut[];
  alertRules: AlertRuleOut[];
  unreadCount: number;
  isLoadingCore: boolean;
  isLoadingSummary: boolean;
  loadError: string | null;
  refreshAll: () => Promise<void>;
  refreshSummary: (wardId?: string | null) => Promise<void>;
  refreshAlertRules: () => Promise<void>;
  upsertWard: (ward: WardOut) => void;
  removeWard: (wardId: string) => void;
  upsertBed: (bed: BedOut) => void;
  removeBed: (bedId: string) => void;
  upsertOxygen: (device: OxygenDeviceOut) => void;
  removeOxygen: (deviceId: string) => void;
  upsertBlood: (product: BloodProductOut) => void;
  removeBlood: (productId: string) => void;
  upsertReservation: (reservation: ReservationOut) => void;
  upsertNotification: (notification: NotificationOut) => void;
  markAllNotificationsReadLocally: () => void;
  upsertAlertRule: (rule: AlertRuleOut) => void;
  removeAlertRule: (ruleId: string) => void;
}

const ClinicalDataContext = createContext<ClinicalDataContextValue | null>(null);

function upsertById<T extends { id: string }>(
  list: T[],
  item: T,
  prependOnInsert = false
): T[] {
  const index = list.findIndex((existing) => existing.id === item.id);
  if (index === -1) {
    return prependOnInsert ? [item, ...list] : [...list, item];
  }
  const next = list.slice();
  next[index] = item;
  return next;
}

export function ClinicalDataProvider({ children }: { children: ReactNode }) {
  const { user, accessToken, activeOrgId, canAdminHospital } = useAuth();
  const { pushToast } = useToast();

  const [summary, setSummary] = useState<DashboardSummaryOut | null>(null);
  const [summaryWardId, setSummaryWardIdState] = useState<string | null>(null);
  const [wards, setWards] = useState<WardOut[]>([]);
  const [beds, setBeds] = useState<BedOut[]>([]);
  const [oxygen, setOxygen] = useState<OxygenDeviceOut[]>([]);
  const [blood, setBlood] = useState<BloodProductOut[]>([]);
  const [reservations, setReservations] = useState<ReservationOut[]>([]);
  const [notifications, setNotifications] = useState<NotificationOut[]>([]);
  const [alertRules, setAlertRules] = useState<AlertRuleOut[]>([]);
  const [isLoadingCore, setIsLoadingCore] = useState<boolean>(false);
  const [isLoadingSummary, setIsLoadingSummary] = useState<boolean>(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const summaryWardIdRef = useRef<string | null>(summaryWardId);
  summaryWardIdRef.current = summaryWardId;

  const summaryDebounceRef = useRef<number | null>(null);
  const lastExternalToastAtRef = useRef<number>(0);

  const resetData = useCallback(() => {
    setSummary(null);
    setSummaryWardIdState(null);
    setWards([]);
    setBeds([]);
    setOxygen([]);
    setBlood([]);
    setReservations([]);
    setNotifications([]);
    setAlertRules([]);
    setLoadError(null);
  }, []);

  const refreshSummary = useCallback(
    async (wardIdOverride?: string | null) => {
      if (!user || !activeOrgId) return;
      const targetWardId =
        wardIdOverride !== undefined ? wardIdOverride : summaryWardIdRef.current;
      setIsLoadingSummary(true);
      try {
        const nextSummary = await api.getDashboardSummary(targetWardId);
        setSummary(nextSummary);
      } catch {
        // Garde le dernier état valide sans bloquer la vue
      } finally {
        setIsLoadingSummary(false);
      }
    },
    [user, activeOrgId]
  );

  const scheduleSummaryRefresh = useCallback(() => {
    if (summaryDebounceRef.current !== null) {
      window.clearTimeout(summaryDebounceRef.current);
    }
    summaryDebounceRef.current = window.setTimeout(() => {
      summaryDebounceRef.current = null;
      void refreshSummary();
    }, 250);
  }, [refreshSummary]);

  const refreshAlertRules = useCallback(async () => {
    if (!user || !activeOrgId || !canAdminHospital) {
      setAlertRules([]);
      return;
    }
    try {
      const rules = await api.listAlertRules();
      setAlertRules(rules);
    } catch {
      // Silencieux si non autorisé
    }
  }, [user, activeOrgId, canAdminHospital]);

  const refreshAll = useCallback(async () => {
    if (!user || !activeOrgId) {
      resetData();
      return;
    }
    setIsLoadingCore(true);
    setLoadError(null);
    try {
      const [
        summaryRes,
        wardsRes,
        bedsRes,
        oxygenRes,
        bloodRes,
        reservationsRes,
        notificationsRes,
        rulesRes,
      ] = await Promise.all([
        api.getDashboardSummary(summaryWardIdRef.current),
        api.listWards(),
        api.listBeds(),
        api.listOxygen(),
        api.listBlood(),
        api.listReservations(),
        api.listNotifications({ limit: 100 }),
        canAdminHospital ? api.listAlertRules() : Promise.resolve<AlertRuleOut[]>([]),
      ]);

      setSummary(summaryRes);
      setWards(wardsRes);
      setBeds(bedsRes);
      setOxygen(oxygenRes);
      setBlood(bloodRes);
      setReservations(reservationsRes);
      setNotifications(notificationsRes);
      setAlertRules(rulesRes);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Impossible de charger les données cliniques de l'établissement.";
      setLoadError(msg);
    } finally {
      setIsLoadingCore(false);
    }
  }, [user, activeOrgId, canAdminHospital, resetData]);

  // Reload whenever active organization changes
  useEffect(() => {
    if (!user || !activeOrgId) {
      resetData();
      return;
    }
    setSummaryWardIdState(null);
    summaryWardIdRef.current = null;
    void refreshAll();
  }, [user, activeOrgId, refreshAll, resetData]);

  useEffect(() => {
    return () => {
      if (summaryDebounceRef.current !== null) {
        window.clearTimeout(summaryDebounceRef.current);
      }
    };
  }, []);

  const setSummaryWardId = useCallback(
    (wardId: string | null) => {
      setSummaryWardIdState(wardId);
      summaryWardIdRef.current = wardId;
      void refreshSummary(wardId);
    },
    [refreshSummary]
  );

  // Handlers de mutation locale
  const upsertWard = useCallback(
    (ward: WardOut) => {
      setWards((prev) => upsertById(prev, ward));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const removeWard = useCallback(
    (wardId: string) => {
      setWards((prev) => prev.filter((w) => w.id !== wardId));
      if (summaryWardIdRef.current === wardId) {
        setSummaryWardIdState(null);
        summaryWardIdRef.current = null;
      }
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const upsertBed = useCallback(
    (bed: BedOut) => {
      setBeds((prev) => upsertById(prev, bed));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const removeBed = useCallback(
    (bedId: string) => {
      setBeds((prev) => prev.filter((b) => b.id !== bedId));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const upsertOxygen = useCallback(
    (device: OxygenDeviceOut) => {
      setOxygen((prev) => upsertById(prev, device));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const removeOxygen = useCallback(
    (deviceId: string) => {
      setOxygen((prev) => prev.filter((o) => o.id !== deviceId));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const upsertBlood = useCallback(
    (product: BloodProductOut) => {
      setBlood((prev) => upsertById(prev, product));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const removeBlood = useCallback(
    (productId: string) => {
      setBlood((prev) => prev.filter((b) => b.id !== productId));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const upsertReservation = useCallback(
    (reservation: ReservationOut) => {
      setReservations((prev) => upsertById(prev, reservation, true));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const upsertNotification = useCallback(
    (notification: NotificationOut) => {
      setNotifications((prev) => upsertById(prev, notification, true));
      scheduleSummaryRefresh();
    },
    [scheduleSummaryRefresh]
  );

  const markAllNotificationsReadLocally = useCallback(() => {
    const nowIso = new Date().toISOString();
    setNotifications((prev) =>
      prev.map((n) =>
        n.is_read ? n : { ...n, is_read: true, acknowledged_at: nowIso }
      )
    );
    scheduleSummaryRefresh();
  }, [scheduleSummaryRefresh]);

  const upsertAlertRule = useCallback((rule: AlertRuleOut) => {
    setAlertRules((prev) => upsertById(prev, rule, true));
  }, []);

  const removeAlertRule = useCallback((ruleId: string) => {
    setAlertRules((prev) => prev.filter((r) => r.id !== ruleId));
  }, []);

  // Traitement temps réel WebSocket
  const handleWsEvent = useCallback(
    (event: WsEvent) => {
      if (event.type === "PONG" || event.type === "CONNECTED") return;

      if (event.source === "external") {
        const now = Date.now();
        if (now - lastExternalToastAtRef.current > 2500) {
          lastExternalToastAtRef.current = now;
          pushToast({
            tone: "external",
            title: "Synchronisé depuis un SIH externe (OpenHIM / FHIR)",
          });
        }
      }

      switch (event.type) {
        case "WARD_CREATED":
        case "WARD_UPDATED":
          setWards((prev) => upsertById(prev, event.payload));
          scheduleSummaryRefresh();
          break;
        case "WARD_DELETED":
          setWards((prev) => prev.filter((w) => w.id !== event.payload.id));
          if (summaryWardIdRef.current === event.payload.id) {
            setSummaryWardIdState(null);
            summaryWardIdRef.current = null;
          }
          scheduleSummaryRefresh();
          break;
        case "BED_CREATED":
        case "BED_UPDATED":
          setBeds((prev) => upsertById(prev, event.payload));
          scheduleSummaryRefresh();
          break;
        case "BED_DELETED":
          setBeds((prev) => prev.filter((b) => b.id !== event.payload.id));
          scheduleSummaryRefresh();
          break;
        case "OXYGEN_CREATED":
        case "OXYGEN_UPDATED":
          setOxygen((prev) => upsertById(prev, event.payload));
          scheduleSummaryRefresh();
          break;
        case "OXYGEN_DELETED":
          setOxygen((prev) => prev.filter((d) => d.id !== event.payload.id));
          scheduleSummaryRefresh();
          break;
        case "BLOOD_CREATED":
        case "BLOOD_UPDATED":
          setBlood((prev) => upsertById(prev, event.payload));
          scheduleSummaryRefresh();
          break;
        case "BLOOD_DELETED":
          setBlood((prev) => prev.filter((b) => b.id !== event.payload.id));
          scheduleSummaryRefresh();
          break;
        case "RESERVATION_CREATED":
        case "RESERVATION_UPDATED":
          setReservations((prev) => upsertById(prev, event.payload, true));
          scheduleSummaryRefresh();
          break;
        case "NOTIFICATION_CREATED":
        case "NOTIFICATION_UPDATED":
          setNotifications((prev) => upsertById(prev, event.payload, true));
          scheduleSummaryRefresh();
          break;
        case "RESOURCE_DELETED": {
          const { id, resource_type } = event.payload;
          if (resource_type === "Location") {
            setBeds((prev) => prev.filter((b) => b.id !== id));
            setWards((prev) => prev.filter((w) => w.id !== id));
            if (summaryWardIdRef.current === id) {
              setSummaryWardIdState(null);
              summaryWardIdRef.current = null;
            }
          } else if (resource_type === "Device") {
            setOxygen((prev) => prev.filter((d) => d.id !== id));
          } else if (resource_type === "BiologicallyDerivedProduct") {
            setBlood((prev) => prev.filter((b) => b.id !== id));
          } else if (resource_type === "SupplyRequest") {
            setReservations((prev) => prev.filter((r) => r.id !== id));
          } else {
            // Repli défensif si resource_type absent
            setBeds((prev) => prev.filter((b) => b.id !== id));
            setWards((prev) => prev.filter((w) => w.id !== id));
            setOxygen((prev) => prev.filter((d) => d.id !== id));
            setBlood((prev) => prev.filter((b) => b.id !== id));
          }
          scheduleSummaryRefresh();
          break;
        }
      }
    },
    [pushToast, scheduleSummaryRefresh]
  );

  const wsStatus = useResourceWebSocket({
    organizationId: user ? activeOrgId : null,
    accessToken: user ? accessToken : null,
    onEvent: handleWsEvent,
  });

  const unreadCount = useMemo(
    () => notifications.filter((n) => !n.is_read).length,
    [notifications]
  );

  const value = useMemo<ClinicalDataContextValue>(
    () => ({
      wsStatus,
      summary,
      summaryWardId,
      setSummaryWardId,
      wards,
      beds,
      oxygen,
      blood,
      reservations,
      notifications,
      alertRules,
      unreadCount,
      isLoadingCore,
      isLoadingSummary,
      loadError,
      refreshAll,
      refreshSummary,
      refreshAlertRules,
      upsertWard,
      removeWard,
      upsertBed,
      removeBed,
      upsertOxygen,
      removeOxygen,
      upsertBlood,
      removeBlood,
      upsertReservation,
      upsertNotification,
      markAllNotificationsReadLocally,
      upsertAlertRule,
      removeAlertRule,
    }),
    [
      wsStatus,
      summary,
      summaryWardId,
      setSummaryWardId,
      wards,
      beds,
      oxygen,
      blood,
      reservations,
      notifications,
      alertRules,
      unreadCount,
      isLoadingCore,
      isLoadingSummary,
      loadError,
      refreshAll,
      refreshSummary,
      refreshAlertRules,
      upsertWard,
      removeWard,
      upsertBed,
      removeBed,
      upsertOxygen,
      removeOxygen,
      upsertBlood,
      removeBlood,
      upsertReservation,
      upsertNotification,
      markAllNotificationsReadLocally,
      upsertAlertRule,
      removeAlertRule,
    ]
  );

  return (
    <ClinicalDataContext.Provider value={value}>
      {children}
    </ClinicalDataContext.Provider>
  );
}

export function useClinicalData(): ClinicalDataContextValue {
  const ctx = useContext(ClinicalDataContext);
  if (!ctx) {
    throw new Error(
      "useClinicalData doit être utilisé dans ClinicalDataProvider"
    );
  }
  return ctx;
}

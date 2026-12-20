import { useMemo, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Check,
  CheckCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import {
  formatRelativeTime,
  RESOURCE_TYPE_LABELS,
  SEVERITY_LABELS,
} from "../../utils/clinical";

interface NotificationsDrawerProps {
  open: boolean;
  onClose: () => void;
  onNavigateToRules: () => void;
}

export function NotificationsDrawer({
  open,
  onClose,
  onNavigateToRules,
}: NotificationsDrawerProps) {
  const { canOperate, canAdminHospital } = useAuth();
  const {
    notifications,
    unreadCount,
    upsertNotification,
    markAllNotificationsReadLocally,
  } = useClinicalData();
  const { pushToast } = useToast();

  const [onlyUnread, setOnlyUnread] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [isMarkingAll, setIsMarkingAll] = useState(false);

  const visibleNotifications = useMemo(() => {
    const filtered = onlyUnread
      ? notifications.filter((n) => !n.is_read)
      : notifications;
    return [...filtered].sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    );
  }, [notifications, onlyUnread]);

  if (!open) return null;

  const handleMarkRead = async (notificationId: string) => {
    if (!canOperate) return;
    setBusyId(notificationId);
    try {
      const updated = await api.markNotificationRead(notificationId);
      upsertNotification(updated);
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Impossible d'acquitter la notification",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (!canOperate || unreadCount === 0) return;
    setIsMarkingAll(true);
    try {
      await api.markAllNotificationsRead();
      markAllNotificationsReadLocally();
      pushToast({
        tone: "success",
        title: "Toutes les alertes ont été acquittées",
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Erreur lors de l'acquittement global",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setIsMarkingAll(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-[2px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Notifications et alertes cliniques"
    >
      <div
        className="flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-4 border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Alertes cliniques
            </h2>
            <p className="text-xs text-slate-500 tabular-nums dark:text-slate-400">
              {unreadCount > 0
                ? `${unreadCount} alerte(s) non acquittée(s)`
                : "Aucune alerte en attente"}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer le panneau de notifications"
            className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-3 dark:border-slate-800">
          <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setOnlyUnread(false)}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors whitespace-nowrap ${
                !onlyUnread
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Toutes ({notifications.length})
            </button>
            <button
              type="button"
              onClick={() => setOnlyUnread(true)}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors whitespace-nowrap ${
                onlyUnread
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Non lues ({unreadCount})
            </button>
          </div>

          {canOperate && unreadCount > 0 && (
            <button
              type="button"
              disabled={isMarkingAll}
              onClick={handleMarkAllRead}
              className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium text-teal-700 transition-colors hover:bg-teal-50 disabled:opacity-50 whitespace-nowrap dark:text-teal-400 dark:hover:bg-teal-950/50"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              Tout marquer comme lu
            </button>
          )}
        </div>

        {/* List */}
        <div className="flex-1 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-800">
          {visibleNotifications.length === 0 ? (
            <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
              <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                {onlyUnread
                  ? "Toutes les alertes sont acquittées"
                  : "Aucune notification enregistrée"}
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Les alertes déclenchées par les seuils critiques apparaissent ici
                en temps réel.
              </p>
            </div>
          ) : (
            visibleNotifications.map((notif) => {
              const isCritical = notif.severity === "CRITICAL";
              return (
                <div
                  key={notif.id}
                  className={`px-5 py-4 transition-colors ${
                    notif.is_read
                      ? "bg-white dark:bg-slate-900"
                      : "bg-slate-50/90 dark:bg-slate-800/40"
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5 min-w-0">
                      {isCritical ? (
                        <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                      )}
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5 text-xs">
                          <span
                            className={`font-semibold ${
                              isCritical
                                ? "text-rose-700 dark:text-rose-400"
                                : "text-amber-700 dark:text-amber-400"
                            }`}
                          >
                            {SEVERITY_LABELS[notif.severity]}
                          </span>
                          <span className="text-slate-400">·</span>
                          <span className="text-slate-600 dark:text-slate-300">
                            {RESOURCE_TYPE_LABELS[notif.resource_type]}
                          </span>
                          <span className="text-slate-400">·</span>
                          <span className="font-mono text-slate-500 tabular-nums dark:text-slate-400">
                            {formatRelativeTime(notif.created_at)}
                          </span>
                        </div>
                        <p className="mt-1 text-sm font-medium text-slate-900 dark:text-slate-100">
                          {notif.title}
                        </p>
                        <p className="mt-0.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                          {notif.message}
                        </p>
                      </div>
                    </div>

                    {!notif.is_read && canOperate && (
                      <button
                        type="button"
                        disabled={busyId === notif.id}
                        onClick={() => handleMarkRead(notif.id)}
                        title="Acquitter cette alerte"
                        className="inline-flex h-8 shrink-0 items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 transition-colors hover:border-teal-600 hover:text-teal-700 disabled:opacity-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-teal-500 dark:hover:text-teal-400"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Acquitter
                      </button>
                    )}
                    {notif.is_read && (
                      <span className="shrink-0 text-xs text-slate-400 dark:text-slate-500">
                        Lu
                      </span>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Footer */}
        {canAdminHospital && (
          <div className="border-t border-slate-200 px-5 py-3 dark:border-slate-800">
            <button
              type="button"
              onClick={() => {
                onClose();
                onNavigateToRules();
              }}
              className="flex h-10 w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Configurer les règles de seuils critiques
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

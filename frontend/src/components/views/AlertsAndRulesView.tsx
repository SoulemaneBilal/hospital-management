import { useMemo, useState, type FormEvent } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Check,
  CheckCheck,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import type {
  AlertResourceType,
  AlertRuleOut,
  NotificationSeverity,
} from "../../types/api";
import {
  BLOOD_COMPONENT_LABELS,
  BLOOD_COMPONENT_ORDER,
  BLOOD_GROUP_ORDER,
  formatDateTime,
  OXYGEN_TYPE_LABELS,
  OXYGEN_TYPE_ORDER,
  RESOURCE_TYPE_LABELS,
  SEVERITY_LABELS,
} from "../../utils/clinical";
import { Modal } from "../ui/Modal";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { EmptyState, ErrorBanner, SkeletonRows } from "../ui/StateViews";

export function AlertsAndRulesView() {
  const { canOperate, canAdminHospital } = useAuth();
  const {
    wards,
    notifications,
    unreadCount,
    alertRules,
    isLoadingCore,
    loadError,
    refreshAll,
    upsertNotification,
    markAllNotificationsReadLocally,
    upsertAlertRule,
    removeAlertRule,
  } = useClinicalData();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<"notifications" | "rules">(
    canAdminHospital ? "rules" : "notifications"
  );
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [isMarkingAll, setIsMarkingAll] = useState(false);

  // Modal AlertRule Create / Edit
  const [ruleModalOpen, setRuleModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<AlertRuleOut | null>(null);
  const [resourceType, setResourceType] = useState<AlertResourceType>("BED");
  const [filterKey, setFilterKey] = useState<string>("");
  const [filterValue, setFilterValue] = useState<string>("");
  const [minAvailable, setMinAvailable] = useState<number>(2);
  const [severity, setSeverity] = useState<NotificationSeverity>("WARNING");
  const [isActive, setIsActive] = useState<boolean>(true);
  const [ruleFormError, setRuleFormError] = useState<string | null>(null);
  const [isSavingRule, setIsSavingRule] = useState(false);

  // Delete confirm
  const [deleteTarget, setDeleteTarget] = useState<AlertRuleOut | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const wardNameById = useMemo(() => {
    const map = new Map<string, string>();
    for (const w of wards) map.set(w.id, w.name);
    return map;
  }, [wards]);

  const sortedNotifications = useMemo(() => {
    const list = unreadOnly
      ? notifications.filter((n) => !n.is_read)
      : notifications;
    return [...list].sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    );
  }, [notifications, unreadOnly]);

  const formatRuleScope = (rule: AlertRuleOut): string => {
    if (!rule.filter_key || !rule.filter_value) {
      return "Tout l'établissement";
    }
    if (rule.filter_key === "ward_id") {
      return `Service : ${wardNameById.get(rule.filter_value) ?? rule.filter_value}`;
    }
    if (rule.filter_key === "device_type") {
      const label =
        OXYGEN_TYPE_LABELS[rule.filter_value as keyof typeof OXYGEN_TYPE_LABELS];
      return `Type : ${label ?? rule.filter_value}`;
    }
    if (rule.filter_key === "blood_group") {
      return `Groupe sanguin : ${rule.filter_value}`;
    }
    if (rule.filter_key === "component") {
      const label =
        BLOOD_COMPONENT_LABELS[
          rule.filter_value as keyof typeof BLOOD_COMPONENT_LABELS
        ];
      return `Composant : ${label ?? rule.filter_value}`;
    }
    return `${rule.filter_key} = ${rule.filter_value}`;
  };

  const handleAckNotification = async (id: string) => {
    if (!canOperate) return;
    setBusyId(id);
    try {
      const updated = await api.markNotificationRead(id);
      upsertNotification(updated);
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Impossible d'acquitter l'alerte",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleAckAll = async () => {
    if (!canOperate || unreadCount === 0) return;
    setIsMarkingAll(true);
    try {
      await api.markAllNotificationsRead();
      markAllNotificationsReadLocally();
      pushToast({
        tone: "success",
        title: "Toutes les notifications ont été marquées comme lues",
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

  const openCreateRule = () => {
    setEditingRule(null);
    setResourceType("BED");
    setFilterKey("");
    setFilterValue("");
    setMinAvailable(2);
    setSeverity("WARNING");
    setIsActive(true);
    setRuleFormError(null);
    setRuleModalOpen(true);
  };

  const openEditRule = (rule: AlertRuleOut) => {
    setEditingRule(rule);
    setResourceType(rule.resource_type);
    setFilterKey(rule.filter_key ?? "");
    setFilterValue(rule.filter_value ?? "");
    setMinAvailable(rule.min_available);
    setSeverity(rule.severity);
    setIsActive(rule.is_active);
    setRuleFormError(null);
    setRuleModalOpen(true);
  };

  const handleToggleRuleActive = async (rule: AlertRuleOut) => {
    if (!canAdminHospital) return;
    setBusyId(rule.id);
    try {
      const updated = await api.updateAlertRule(rule.id, {
        is_active: !rule.is_active,
      });
      upsertAlertRule(updated);
      pushToast({
        tone: "info",
        title: updated.is_active ? "Règle activée" : "Règle mise en pause",
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Modification de la règle impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleSaveRule = async (e: FormEvent) => {
    e.preventDefault();
    if (minAvailable < 1) {
      setRuleFormError("Le seuil minimum disponible doit être au moins 1.");
      return;
    }

    if (!editingRule && filterKey && !filterValue) {
      setRuleFormError("Veuillez sélectionner une valeur pour le filtre choisi.");
      return;
    }

    setRuleFormError(null);
    setIsSavingRule(true);
    try {
      if (editingRule) {
        // AlertRuleUpdate : seuls min_available, severity et is_active sont modifiables en PATCH
        const updated = await api.updateAlertRule(editingRule.id, {
          min_available: minAvailable,
          severity,
          is_active: isActive,
        });
        upsertAlertRule(updated);
        pushToast({ tone: "success", title: "Règle d'alerte mise à jour" });
      } else {
        const created = await api.createAlertRule({
          resource_type: resourceType,
          filter_key: filterKey || null,
          filter_value: filterKey ? filterValue : null,
          min_available: minAvailable,
          severity,
          is_active: isActive,
        });
        upsertAlertRule(created);
        pushToast({ tone: "success", title: "Règle d'alerte créée" });
      }
      setRuleModalOpen(false);
    } catch (err) {
      setRuleFormError(
        err instanceof ApiError ? err.message : "Erreur lors de l'enregistrement."
      );
    } finally {
      setIsSavingRule(false);
    }
  };

  const handleConfirmDeleteRule = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await api.deleteAlertRule(deleteTarget.id);
      removeAlertRule(deleteTarget.id);
      pushToast({ tone: "success", title: "Règle d'alerte supprimée" });
      setDeleteTarget(null);
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Suppression impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setIsDeleting(false);
    }
  };

  const availableFilterKeys = useMemo(() => {
    if (resourceType === "BED") {
      return [{ value: "ward_id", label: "Par service hospitalier" }];
    }
    if (resourceType === "OXYGEN") {
      return [
        { value: "ward_id", label: "Par service hospitalier" },
        { value: "device_type", label: "Par catégorie d'équipement" },
      ];
    }
    return [
      { value: "blood_group", label: "Par groupe sanguin" },
      { value: "component", label: "Par composant sanguin" },
    ];
  }, [resourceType]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Alertes &amp; Seuils critiques
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Notifications déclenchées en temps réel et paramétrage des seuils de
            vigilance de l&apos;établissement.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1 rounded-lg bg-slate-200/70 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setActiveTab("notifications")}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                activeTab === "notifications"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Notifications ({unreadCount} non lues)
            </button>
            {canAdminHospital && (
              <button
                type="button"
                onClick={() => setActiveTab("rules")}
                className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                  activeTab === "rules"
                    ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                Règles de seuils ({alertRules.length})
              </button>
            )}
          </div>

          {canAdminHospital && activeTab === "rules" && (
            <button
              type="button"
              onClick={openCreateRule}
              className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white transition-colors hover:bg-teal-800 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              <Plus className="h-4 w-4" />
              Nouvelle règle
            </button>
          )}
        </div>
      </div>

      {loadError && (
        <ErrorBanner message={loadError} onRetry={() => void refreshAll()} />
      )}

      {isLoadingCore ? (
        <SkeletonRows rows={4} />
      ) : activeTab === "notifications" || !canAdminHospital ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
              <button
                type="button"
                onClick={() => setUnreadOnly(false)}
                className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                  !unreadOnly
                    ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                Toutes ({notifications.length})
              </button>
              <button
                type="button"
                onClick={() => setUnreadOnly(true)}
                className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                  unreadOnly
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
                onClick={() => void handleAckAll()}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:border-teal-600 hover:text-teal-700 disabled:opacity-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:border-teal-500 dark:hover:text-teal-400"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                Tout marquer comme lu
              </button>
            )}
          </div>

          {sortedNotifications.length === 0 ? (
            <EmptyState
              title="Aucune notification"
              description={
                unreadOnly
                  ? "Toutes les alertes de l'établissement ont été acquittées."
                  : "Les notifications générées lorsque les stocks passent sous un seuil critique apparaîtront ici."
              }
            />
          ) : (
            <div className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
              {sortedNotifications.map((notif) => {
                const isCritical = notif.severity === "CRITICAL";
                return (
                  <div
                    key={notif.id}
                    className={`flex flex-col justify-between gap-4 px-5 py-4 sm:flex-row sm:items-center ${
                      notif.is_read ? "" : "bg-slate-50/80 dark:bg-slate-800/40"
                    }`}
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      {isCritical ? (
                        <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                      )}
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2 text-xs">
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
                          <span className="font-mono tabular-nums text-slate-500 dark:text-slate-400">
                            {formatDateTime(notif.created_at)}
                          </span>
                        </div>
                        <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
                          {notif.title}
                        </p>
                        <p className="mt-0.5 text-sm text-slate-600 dark:text-slate-300">
                          {notif.message}
                        </p>
                      </div>
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      {!notif.is_read && canOperate ? (
                        <button
                          type="button"
                          disabled={busyId === notif.id}
                          onClick={() => void handleAckNotification(notif.id)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:border-teal-600 hover:text-teal-700 disabled:opacity-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:border-teal-500 dark:hover:text-teal-400"
                        >
                          <Check className="h-3.5 w-3.5" />
                          Acquitter
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400 dark:text-slate-500">
                          {notif.is_read
                            ? `Acquittée ${
                                notif.acknowledged_at
                                  ? `le ${formatDateTime(notif.acknowledged_at)}`
                                  : ""
                              }`
                            : "En attente"}
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        /* Onglet Règles de seuils critiques (HOSPITAL_ADMIN+) */
        <>
          {alertRules.length === 0 ? (
            <EmptyState
              title="Aucune règle de seuil configurée"
              description="Créez des règles automatiques pour recevoir une alerte dès que les lits libres, équipements d'oxygène ou poches sanguines descendent sous un seuil critique."
              action={
                <button
                  type="button"
                  onClick={openCreateRule}
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
                >
                  <Plus className="h-4 w-4" />
                  Créer une première règle
                </button>
              }
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
              <table className="w-full min-w-[700px] text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <tr>
                    <th className="px-5 py-3">Ressource</th>
                    <th className="px-4 py-3">Périmètre / Filtre</th>
                    <th className="px-4 py-3 text-right">Seuil min.</th>
                    <th className="px-4 py-3">Sévérité</th>
                    <th className="px-4 py-3">État</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {alertRules.map((rule) => (
                    <tr
                      key={rule.id}
                      className="transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-3.5 font-medium text-slate-900 dark:text-slate-100">
                        {RESOURCE_TYPE_LABELS[rule.resource_type]}
                      </td>
                      <td className="px-4 py-3.5 text-slate-600 dark:text-slate-300">
                        {formatRuleScope(rule)}
                      </td>
                      <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                        &lt; {rule.min_available}
                      </td>
                      <td className="px-4 py-3.5">
                        <span
                          className={`text-xs font-semibold ${
                            rule.severity === "CRITICAL"
                              ? "text-rose-700 dark:text-rose-400"
                              : "text-amber-700 dark:text-amber-400"
                          }`}
                        >
                          {SEVERITY_LABELS[rule.severity]}
                        </span>
                      </td>
                      <td className="px-4 py-3.5">
                        <button
                          type="button"
                          disabled={busyId === rule.id}
                          onClick={() => void handleToggleRuleActive(rule)}
                          className={`text-xs font-medium underline-offset-2 hover:underline ${
                            rule.is_active
                              ? "text-emerald-700 dark:text-emerald-400"
                              : "text-slate-500 dark:text-slate-400"
                          }`}
                        >
                          {rule.is_active ? "Active" : "En pause"}
                        </button>
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => openEditRule(rule)}
                            title="Modifier seuil / sévérité / état"
                            className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(rule)}
                            title="Supprimer cette règle"
                            className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700 dark:text-slate-400 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {/* Modal Create / Edit AlertRule */}
      <Modal
        open={ruleModalOpen}
        onClose={() => setRuleModalOpen(false)}
        title={
          editingRule
            ? "Modifier la règle d'alerte"
            : "Nouvelle règle de seuil critique"
        }
        subtitle={
          editingRule
            ? "En édition, seuls le seuil minimum, la sévérité et l'état actif sont modifiables."
            : "Déclenche automatiquement une notification in-app dès que la disponibilité passe sous le seuil."
        }
      >
        <form onSubmit={handleSaveRule} className="space-y-4">
          {ruleFormError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {ruleFormError}
            </div>
          )}

          {editingRule ? (
            /* Lecture seule stricte de resource_type, filter_key, filter_value après création */
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/60">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <span className="text-slate-500 dark:text-slate-400">
                    Type de ressource (lecture seule)
                  </span>
                  <p className="mt-0.5 font-semibold text-slate-900 dark:text-slate-100">
                    {RESOURCE_TYPE_LABELS[editingRule.resource_type]}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500 dark:text-slate-400">
                    Périmètre / Filtre (lecture seule)
                  </span>
                  <p className="mt-0.5 font-semibold text-slate-900 dark:text-slate-100">
                    {formatRuleScope(editingRule)}
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Type de ressource *
                </label>
                <select
                  value={resourceType}
                  onChange={(e) => {
                    setResourceType(e.target.value as AlertResourceType);
                    setFilterKey("");
                    setFilterValue("");
                  }}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                >
                  <option value="BED">Lits</option>
                  <option value="OXYGEN">Oxygène</option>
                  <option value="BLOOD">Banque de sang</option>
                </select>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Filtre optionnel
                  </label>
                  <select
                    value={filterKey}
                    onChange={(e) => {
                      setFilterKey(e.target.value);
                      setFilterValue("");
                    }}
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  >
                    <option value="">Tout l&apos;établissement</option>
                    {availableFilterKeys.map((fk) => (
                      <option key={fk.value} value={fk.value}>
                        {fk.label}
                      </option>
                    ))}
                  </select>
                </div>

                {filterKey && (
                  <div>
                    <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                      Valeur du filtre *
                    </label>
                    <select
                      required
                      value={filterValue}
                      onChange={(e) => setFilterValue(e.target.value)}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                    >
                      <option value="">Sélectionner…</option>
                      {filterKey === "ward_id" &&
                        wards.map((w) => (
                          <option key={w.id} value={w.id}>
                            {w.name}
                          </option>
                        ))}
                      {filterKey === "device_type" &&
                        OXYGEN_TYPE_ORDER.map((t) => (
                          <option key={t} value={t}>
                            {OXYGEN_TYPE_LABELS[t]}
                          </option>
                        ))}
                      {filterKey === "blood_group" &&
                        BLOOD_GROUP_ORDER.map((g) => (
                          <option key={g} value={g}>
                            {g}
                          </option>
                        ))}
                      {filterKey === "component" &&
                        BLOOD_COMPONENT_ORDER.map((c) => (
                          <option key={c} value={c}>
                            {BLOOD_COMPONENT_LABELS[c]}
                          </option>
                        ))}
                    </select>
                  </div>
                )}
              </div>
            </>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Seuil minimum disponible *
              </label>
              <input
                type="number"
                required
                min={1}
                value={minAvailable}
                onChange={(e) => {
                  const n = Number.parseInt(e.target.value, 10);
                  setMinAvailable(Number.isNaN(n) ? 1 : n);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm tabular-nums text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Sévérité *
              </label>
              <select
                value={severity}
                onChange={(e) =>
                  setSeverity(e.target.value as NotificationSeverity)
                }
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="WARNING">Avertissement (WARNING)</option>
                <option value="CRITICAL">Critique (CRITICAL)</option>
              </select>
            </div>
          </div>

          <label className="flex cursor-pointer items-center gap-2.5 text-sm text-slate-700 dark:text-slate-300">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-teal-700 focus:ring-teal-600 dark:border-slate-700"
            />
            <span>Règle active</span>
          </label>

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setRuleModalOpen(false)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSavingRule}
              className="h-10 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              {isSavingRule ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        destructive
        isSubmitting={isDeleting}
        title="Supprimer cette règle d'alerte ?"
        message="Les notifications déjà générées resteront visibles dans l'historique, mais ce seuil ne déclenchera plus d'alerte."
        confirmLabel="Supprimer"
        onConfirm={() => void handleConfirmDeleteRule()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

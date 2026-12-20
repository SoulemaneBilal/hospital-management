import { useMemo, useState } from "react";
import { CheckCircle2, Plus, XCircle } from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import type {
  ReservableResourceType,
  ReservationOut,
  ReservationStatus,
} from "../../types/api";
import {
  formatDateTime,
  RESERVATION_STATUS_LABELS,
  RESERVATION_STATUS_TEXT_STYLES,
  RESOURCE_TYPE_LABELS,
} from "../../utils/clinical";
import { EmptyState, ErrorBanner, SkeletonRows } from "../ui/StateViews";
import type { ReservationDraft } from "../modals/ReservationModal";

interface ReservationsViewProps {
  onOpenReservation: (draft: ReservationDraft) => void;
}

export function ReservationsView({ onOpenReservation }: ReservationsViewProps) {
  const { canOperate } = useAuth();
  const {
    reservations,
    isLoadingCore,
    loadError,
    refreshAll,
    upsertReservation,
  } = useClinicalData();
  const { pushToast } = useToast();

  const [statusFilter, setStatusFilter] = useState<ReservationStatus | "">(
    "ACTIVE"
  );
  const [resourceFilter, setResourceFilter] = useState<
    ReservableResourceType | ""
  >("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const filteredReservations = useMemo(() => {
    return reservations.filter((res) => {
      if (statusFilter && res.status !== statusFilter) return false;
      if (resourceFilter && res.resource_type !== resourceFilter) return false;
      return true;
    });
  }, [reservations, statusFilter, resourceFilter]);

  const handleFulfill = async (res: ReservationOut) => {
    if (!canOperate) return;
    setBusyId(res.id);
    try {
      const updated = await api.fulfillReservation(res.id);
      upsertReservation(updated);
      void refreshAll();
      pushToast({
        tone: "success",
        title: "Admission / sortie confirmée",
        description: `Réservation pour ${updated.reserved_for} finalisée.`,
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Confirmation impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleCancel = async (res: ReservationOut) => {
    if (!canOperate) return;
    setBusyId(res.id);
    try {
      const updated = await api.cancelReservation(res.id);
      upsertReservation(updated);
      void refreshAll();
      pushToast({
        tone: "info",
        title: "Réservation annulée",
        description: "La ressource cible est de nouveau disponible.",
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Annulation impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Réservations temporaires
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Suivi des blocages en attente d&apos;admission patient ou de
            délivrance matériel / sang.
          </p>
        </div>

        {canOperate && (
          <button
            type="button"
            onClick={() => onOpenReservation({ resourceType: "BED" })}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white transition-colors hover:bg-teal-800 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
          >
            <Plus className="h-4 w-4" />
            Nouvelle réservation
          </button>
        )}
      </div>

      {loadError && (
        <ErrorBanner message={loadError} onRetry={() => void refreshAll()} />
      )}

      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
          {(
            [
              { value: "", label: "Toutes" },
              { value: "ACTIVE", label: "Actives" },
              { value: "FULFILLED", label: "Confirmées" },
              { value: "CANCELLED", label: "Annulées" },
            ] as const
          ).map((item) => (
            <button
              key={item.value || "all"}
              type="button"
              onClick={() => setStatusFilter(item.value)}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                statusFilter === item.value
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <select
          aria-label="Filtrer par type de ressource"
          value={resourceFilter}
          onChange={(e) =>
            setResourceFilter(e.target.value as ReservableResourceType | "")
          }
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">Toutes les ressources</option>
          <option value="BED">Lits</option>
          <option value="OXYGEN">Oxygène</option>
          <option value="BLOOD">Banque de sang</option>
        </select>
      </div>

      {/* Reservations List */}
      {isLoadingCore ? (
        <SkeletonRows rows={4} />
      ) : filteredReservations.length === 0 ? (
        <EmptyState
          title="Aucune réservation affichée"
          description={
            statusFilter === "ACTIVE"
              ? "Aucune réservation temporaire n'est actuellement active."
              : "Aucune réservation ne correspond aux filtres sélectionnés."
          }
          action={
            canOperate ? (
              <button
                type="button"
                onClick={() => onOpenReservation({ resourceType: "BED" })}
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
              >
                <Plus className="h-4 w-4" />
                Créer une réservation
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
          {filteredReservations.map((res) => {
            const isBusy = busyId === res.id;
            return (
              <div
                key={res.id}
                className="flex flex-col justify-between gap-4 px-5 py-4 lg:flex-row lg:items-center"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className={`font-semibold ${RESERVATION_STATUS_TEXT_STYLES[res.status]}`}
                    >
                      {RESERVATION_STATUS_LABELS[res.status]}
                    </span>
                    <span className="text-slate-400">·</span>
                    <span className="font-medium text-slate-700 dark:text-slate-300">
                      {RESOURCE_TYPE_LABELS[res.resource_type]}
                    </span>
                    <span className="text-slate-400">·</span>
                    <span className="font-mono tabular-nums text-slate-600 dark:text-slate-400">
                      Qté : {res.quantity}
                    </span>
                    {res.expires_at && (
                      <>
                        <span className="text-slate-400">·</span>
                        <span className="font-mono tabular-nums text-slate-500 dark:text-slate-400">
                          Expire : {formatDateTime(res.expires_at)}
                        </span>
                      </>
                    )}
                  </div>

                  <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {res.target_label || res.target_fhir_id}
                    <span className="font-normal text-slate-500 dark:text-slate-400">
                      {" "}
                      — pour{" "}
                    </span>
                    {res.reserved_for}
                  </p>

                  {res.reason && (
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Motif : {res.reason}
                    </p>
                  )}
                </div>

                {res.status === "ACTIVE" && canOperate && (
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleFulfill(res)}
                      className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:opacity-50 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Confirmer l&apos;admission/sortie
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleCancel(res)}
                      className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-medium text-slate-700 transition-colors hover:border-rose-400 hover:text-rose-700 disabled:opacity-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:border-rose-500 dark:hover:text-rose-400"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Annuler
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

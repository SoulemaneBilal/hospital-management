import { useMemo, useState, type FormEvent } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CalendarPlus,
  Minus,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import type {
  BloodComponent,
  BloodGroup,
  BloodProductOut,
  BloodProductStatus,
} from "../../types/api";
import {
  BLOOD_COMPONENT_LABELS,
  BLOOD_COMPONENT_ORDER,
  BLOOD_COMPONENT_SHORT,
  BLOOD_GROUP_ORDER,
  BLOOD_STATUS_LABELS,
  BLOOD_STATUS_ORDER,
  BLOOD_STATUS_TEXT_STYLES,
  evaluateBloodExpiration,
} from "../../utils/clinical";
import { Modal } from "../ui/Modal";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { EmptyState, ErrorBanner, SkeletonRows } from "../ui/StateViews";
import type { ReservationDraft } from "../modals/ReservationModal";

interface BloodBankViewProps {
  onOpenReservation: (draft: ReservationDraft) => void;
}

export function BloodBankView({ onOpenReservation }: BloodBankViewProps) {
  const { canOperate, canAdminHospital } = useAuth();
  const {
    blood,
    isLoadingCore,
    loadError,
    refreshAll,
    upsertBlood,
    removeBlood,
  } = useClinicalData();
  const { pushToast } = useToast();

  const [groupFilter, setGroupFilter] = useState<BloodGroup | "">("");
  const [componentFilter, setComponentFilter] = useState<BloodComponent | "">(
    ""
  );
  const [statusFilter, setStatusFilter] = useState<BloodProductStatus | "">("");
  const [onlyExpiring, setOnlyExpiring] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

  // Modal Create/Edit
  const [modalOpen, setModalOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState<BloodProductOut | null>(
    null
  );
  const [bloodGroup, setBloodGroup] = useState<BloodGroup>("O-");
  const [component, setComponent] =
    useState<BloodComponent>("PACKED_RED_CELLS");
  const [quantity, setQuantity] = useState<number>(1);
  const [lotNumber, setLotNumber] = useState("");
  const [initialStatus, setInitialStatus] =
    useState<BloodProductStatus>("AVAILABLE");
  const [expirationDate, setExpirationDate] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  // Delete (réservé HOSPITAL_ADMIN & PLATFORM_ADMIN uniquement)
  const [deleteTarget, setDeleteTarget] = useState<BloodProductOut | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const availableUnitsByGroup = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const prod of blood) {
      if (prod.status === "AVAILABLE" && prod.quantity > 0) {
        counts[prod.blood_group] =
          (counts[prod.blood_group] ?? 0) + prod.quantity;
      }
    }
    return counts;
  }, [blood]);

  const filteredProducts = useMemo(() => {
    return blood
      .filter((prod) => {
        if (groupFilter && prod.blood_group !== groupFilter) return false;
        if (componentFilter && prod.component !== componentFilter) return false;
        if (statusFilter && prod.status !== statusFilter) return false;
        if (onlyExpiring) {
          const exp = evaluateBloodExpiration(prod.expiration_date);
          if (exp.state !== "expiring_soon" && exp.state !== "expired") {
            return false;
          }
        }
        return true;
      })
      .sort((a, b) => {
        if (!a.expiration_date && !b.expiration_date) return 0;
        if (!a.expiration_date) return 1;
        if (!b.expiration_date) return -1;
        return a.expiration_date.localeCompare(b.expiration_date);
      });
  }, [blood, groupFilter, componentFilter, statusFilter, onlyExpiring]);

  const handleQuickStatusUpdate = async (
    prod: BloodProductOut,
    nextStatus: BloodProductStatus,
    nextQty: number
  ) => {
    if (!canOperate) return;
    setBusyId(prod.id);
    try {
      const updated = await api.updateBloodStatus(prod.id, {
        status: nextStatus,
        quantity: Math.max(0, nextQty),
      });
      upsertBlood(updated);
      pushToast({
        tone: "success",
        title: `Lot ${updated.blood_group} mis à jour`,
        description: `${BLOOD_STATUS_LABELS[updated.status]} · ${updated.quantity} unité(s)`,
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Mise à jour du produit sanguin impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  const openCreateModal = () => {
    setEditingProduct(null);
    setBloodGroup(groupFilter || "O-");
    setComponent(componentFilter || "PACKED_RED_CELLS");
    setQuantity(1);
    setLotNumber("");
    setInitialStatus("AVAILABLE");
    setExpirationDate("");
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (prod: BloodProductOut) => {
    setEditingProduct(prod);
    setBloodGroup(prod.blood_group);
    setComponent(prod.component);
    setQuantity(prod.quantity);
    setLotNumber(prod.lot_number ?? "");
    setInitialStatus(prod.status);
    setExpirationDate(prod.expiration_date ?? "");
    setFormError(null);
    setModalOpen(true);
  };

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingProduct && quantity < 1) {
      setFormError("La quantité initiale doit être d'au moins 1 unité.");
      return;
    }
    if (editingProduct && quantity < 0) {
      setFormError("La quantité ne peut pas être négative.");
      return;
    }

    setFormError(null);
    setIsSaving(true);
    try {
      if (editingProduct) {
        const updated = await api.updateBlood(editingProduct.id, {
          blood_group: bloodGroup,
          component,
          quantity,
          lot_number: lotNumber.trim() || null,
          expiration_date: expirationDate || null,
        });
        upsertBlood(updated);
        pushToast({
          tone: "success",
          title: `Lot ${updated.blood_group} mis à jour`,
        });
      } else {
        const created = await api.createBlood({
          blood_group: bloodGroup,
          component,
          quantity,
          lot_number: lotNumber.trim() || null,
          status: initialStatus,
          expiration_date: expirationDate || null,
        });
        upsertBlood(created);
        pushToast({
          tone: "success",
          title: `Lot ${created.blood_group} enregistré`,
        });
      }
      setModalOpen(false);
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.message : "Erreur lors de l'enregistrement."
      );
    } finally {
      setIsSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || !canAdminHospital) return;
    setIsDeleting(true);
    try {
      await api.deleteBlood(deleteTarget.id);
      removeBlood(deleteTarget.id);
      pushToast({
        tone: "success",
        title: `Lot ${deleteTarget.blood_group} supprimé`,
      });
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

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Banque de Sang
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Stocks par groupe ABO/Rhésus et composant, suivi de péremption (alerte
            visuelle à J-7) et délivrance.
          </p>
        </div>

        {canOperate && (
          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white transition-colors hover:bg-teal-800 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
          >
            <Plus className="h-4 w-4" />
            Ajouter un lot / une poche
          </button>
        )}
      </div>

      {loadError && (
        <ErrorBanner message={loadError} onRetry={() => void refreshAll()} />
      )}

      {/* Group Summary Selector Strip */}
      <div className="grid grid-cols-4 gap-2.5 sm:grid-cols-8">
        {BLOOD_GROUP_ORDER.map((group) => {
          const units = availableUnitsByGroup[group] ?? 0;
          const selected = groupFilter === group;
          return (
            <button
              key={group}
              type="button"
              onClick={() => setGroupFilter(selected ? "" : group)}
              className={`flex flex-col items-start justify-between rounded-xl border px-3.5 py-3 text-left transition-colors ${
                selected
                  ? "border-teal-700 bg-teal-50 dark:border-teal-500 dark:bg-teal-950/50"
                  : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
              }`}
            >
              <span className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                {group}
              </span>
              <span
                className={`mt-1 font-mono text-lg font-semibold tabular-nums ${
                  units === 0
                    ? "text-rose-600 dark:text-rose-400"
                    : units <= 2
                      ? "text-amber-600 dark:text-amber-400"
                      : "text-emerald-700 dark:text-emerald-400"
                }`}
              >
                {units}
              </span>
            </button>
          );
        })}
      </div>

      {/* Filters Toolbar */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <select
          aria-label="Filtrer par groupe sanguin"
          value={groupFilter}
          onChange={(e) => setGroupFilter(e.target.value as BloodGroup | "")}
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">Tous les groupes</option>
          {BLOOD_GROUP_ORDER.map((g) => (
            <option key={g} value={g}>
              Groupe {g}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrer par composant"
          value={componentFilter}
          onChange={(e) =>
            setComponentFilter(e.target.value as BloodComponent | "")
          }
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">Tous les composants</option>
          {BLOOD_COMPONENT_ORDER.map((c) => (
            <option key={c} value={c}>
              {BLOOD_COMPONENT_LABELS[c]}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrer par statut"
          value={statusFilter}
          onChange={(e) =>
            setStatusFilter(e.target.value as BloodProductStatus | "")
          }
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">Tous les statuts</option>
          {BLOOD_STATUS_ORDER.map((st) => (
            <option key={st} value={st}>
              {BLOOD_STATUS_LABELS[st]}
            </option>
          ))}
        </select>

        <button
          type="button"
          onClick={() => setOnlyExpiring((v) => !v)}
          className={`inline-flex h-10 items-center gap-1.5 rounded-lg border px-3.5 text-xs font-medium transition-colors whitespace-nowrap ${
            onlyExpiring
              ? "border-amber-600 bg-amber-50 text-amber-800 dark:border-amber-500 dark:bg-amber-950/50 dark:text-amber-300"
              : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:bg-slate-800"
          }`}
        >
          <AlertTriangle className="h-3.5 w-3.5" />
          Péremption ≤ 7 jours
        </button>
      </div>

      {/* Lots Table */}
      {isLoadingCore ? (
        <SkeletonRows rows={5} />
      ) : filteredProducts.length === 0 ? (
        <EmptyState
          title="Aucun produit sanguin trouvé"
          description={
            blood.length === 0
              ? "Enregistrez vos poches et lots sanguins pour suivre le stock par groupe ABO/Rhésus."
              : "Aucun lot ne correspond aux filtres sélectionnés."
          }
          action={
            canOperate && blood.length === 0 ? (
              <button
                type="button"
                onClick={openCreateModal}
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
              >
                <Plus className="h-4 w-4" />
                Ajouter un premier lot
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full min-w-[780px] text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
              <tr>
                <th className="px-5 py-3">Groupe &amp; Composant</th>
                <th className="px-4 py-3">N° Lot</th>
                <th className="px-4 py-3">Péremption</th>
                <th className="px-4 py-3 text-right">Quantité</th>
                <th className="px-4 py-3">Statut</th>
                {(canOperate || canAdminHospital) && (
                  <th className="px-5 py-3 text-right">Actions</th>
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filteredProducts.map((prod) => {
                const exp = evaluateBloodExpiration(prod.expiration_date);
                const isBusy = busyId === prod.id;
                const isExpiredVisual =
                  prod.status === "EXPIRED" || exp.state === "expired";
                const isWarningVisual =
                  !isExpiredVisual &&
                  prod.status !== "DISTRIBUTED" &&
                  exp.state === "expiring_soon";

                return (
                  <tr
                    key={prod.id}
                    className={`transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40 ${
                      isExpiredVisual
                        ? "bg-rose-50/40 dark:bg-rose-950/20"
                        : isWarningVisual
                          ? "bg-amber-50/40 dark:bg-amber-950/20"
                          : ""
                    }`}
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex items-baseline gap-2.5">
                        <span className="font-mono text-base font-bold text-slate-900 dark:text-slate-100">
                          {prod.blood_group}
                        </span>
                        <span className="text-xs text-slate-600 dark:text-slate-300">
                          {BLOOD_COMPONENT_LABELS[prod.component]}
                        </span>
                      </div>
                    </td>

                    <td className="px-4 py-3.5 font-mono text-xs text-slate-600 dark:text-slate-400">
                      {prod.lot_number || "—"}
                    </td>

                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-1.5 text-xs font-mono tabular-nums">
                        {isExpiredVisual ? (
                          <>
                            <AlertOctagon className="h-3.5 w-3.5 shrink-0 text-rose-600 dark:text-rose-400" />
                            <span className="font-semibold text-rose-700 dark:text-rose-400">
                              {exp.label}
                            </span>
                          </>
                        ) : isWarningVisual ? (
                          <>
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                            <span className="font-semibold text-amber-700 dark:text-amber-400">
                              {exp.label}
                            </span>
                          </>
                        ) : (
                          <span className="text-slate-600 dark:text-slate-300">
                            {exp.label}
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="px-4 py-3.5 text-right">
                      {canOperate ? (
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            disabled={isBusy || prod.quantity <= 0}
                            onClick={() =>
                              void handleQuickStatusUpdate(
                                prod,
                                prod.status,
                                prod.quantity - 1
                              )
                            }
                            aria-label="Retirer 1 unité"
                            className="flex h-7 w-7 items-center justify-center rounded border border-slate-200 text-slate-600 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                          <span className="w-9 text-center font-mono text-sm font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                            {prod.quantity}
                          </span>
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() =>
                              void handleQuickStatusUpdate(
                                prod,
                                prod.status,
                                prod.quantity + 1
                              )
                            }
                            aria-label="Ajouter 1 unité"
                            className="flex h-7 w-7 items-center justify-center rounded border border-slate-200 text-slate-600 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        </div>
                      ) : (
                        <span className="font-mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                          {prod.quantity}
                        </span>
                      )}
                    </td>

                    <td className="px-4 py-3.5">
                      {canOperate ? (
                        <select
                          aria-label={`Statut du lot ${prod.blood_group}`}
                          disabled={isBusy}
                          value={prod.status}
                          onChange={(e) =>
                            void handleQuickStatusUpdate(
                              prod,
                              e.target.value as BloodProductStatus,
                              prod.quantity
                            )
                          }
                          className={`h-8 rounded-md border border-slate-200 bg-white px-2 text-xs font-semibold focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 ${BLOOD_STATUS_TEXT_STYLES[prod.status]}`}
                        >
                          {BLOOD_STATUS_ORDER.map((st) => (
                            <option key={st} value={st}>
                              {BLOOD_STATUS_LABELS[st]}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <span
                          className={`text-xs font-semibold ${BLOOD_STATUS_TEXT_STYLES[prod.status]}`}
                        >
                          {BLOOD_STATUS_LABELS[prod.status]}
                        </span>
                      )}
                    </td>

                    {(canOperate || canAdminHospital) && (
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canOperate && (
                            <>
                              <button
                                type="button"
                                disabled={
                                  prod.status !== "AVAILABLE" ||
                                  prod.quantity <= 0 ||
                                  isBusy
                                }
                                onClick={() =>
                                  onOpenReservation({
                                    resourceType: "BLOOD",
                                    targetFhirId: prod.id,
                                    targetLabel: `${prod.blood_group} · ${BLOOD_COMPONENT_SHORT[prod.component]}${
                                      prod.lot_number
                                        ? ` (Lot ${prod.lot_number})`
                                        : ""
                                    }`,
                                    maxBloodQuantity: prod.quantity,
                                  })
                                }
                                className="inline-flex h-8 items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 hover:border-teal-600 hover:text-teal-700 disabled:cursor-not-allowed disabled:opacity-40 whitespace-nowrap dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:border-teal-500 dark:hover:text-teal-400"
                              >
                                <CalendarPlus className="h-3.5 w-3.5" />
                                Réserver
                              </button>
                              <button
                                type="button"
                                onClick={() => openEditModal(prod)}
                                title="Modifier ce lot"
                                className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </button>
                            </>
                          )}
                          {/* DELETE /api/v1/blood/{id} strictement réservé à HOSPITAL_ADMIN et PLATFORM_ADMIN */}
                          {canAdminHospital && (
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(prod)}
                              title="Supprimer ce lot (Admin uniquement)"
                              className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700 dark:text-slate-400 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Modal Create / Edit Blood */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={
          editingProduct
            ? `Modifier lot ${editingProduct.blood_group}`
            : "Nouveau lot / poche sanguine"
        }
      >
        <form onSubmit={handleSave} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {formError}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Groupe sanguin *
              </label>
              <select
                value={bloodGroup}
                onChange={(e) => setBloodGroup(e.target.value as BloodGroup)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm font-semibold text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                {BLOOD_GROUP_ORDER.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Composant *
              </label>
              <select
                value={component}
                onChange={(e) => setComponent(e.target.value as BloodComponent)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                {BLOOD_COMPONENT_ORDER.map((c) => (
                  <option key={c} value={c}>
                    {BLOOD_COMPONENT_LABELS[c]}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Quantité (poches / unités) *
              </label>
              <input
                type="number"
                required
                min={editingProduct ? 0 : 1}
                value={quantity}
                onChange={(e) => {
                  const n = Number.parseInt(e.target.value, 10);
                  setQuantity(Number.isNaN(n) ? 0 : n);
                }}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm tabular-nums text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Date de péremption
              </label>
              <input
                type="date"
                value={expirationDate}
                onChange={(e) => setExpirationDate(e.target.value)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Numéro de lot
              </label>
              <input
                type="text"
                maxLength={128}
                value={lotNumber}
                onChange={(e) => setLotNumber(e.target.value)}
                placeholder="ex. LOT-2026-0842"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            {!editingProduct && (
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Statut initial
                </label>
                <select
                  value={initialStatus}
                  onChange={(e) =>
                    setInitialStatus(e.target.value as BloodProductStatus)
                  }
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                >
                  {BLOOD_STATUS_ORDER.map((st) => (
                    <option key={st} value={st}>
                      {BLOOD_STATUS_LABELS[st]}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="h-10 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              {isSaving ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirm (HOSPITAL_ADMIN+) */}
      <ConfirmDialog
        open={deleteTarget !== null}
        destructive
        isSubmitting={isDeleting}
        title="Supprimer ce lot sanguin ?"
        message={
          deleteTarget
            ? `Confirmez-vous la suppression définitive du lot ${deleteTarget.blood_group} (${BLOOD_COMPONENT_SHORT[deleteTarget.component]}) ?`
            : ""
        }
        confirmLabel="Supprimer"
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

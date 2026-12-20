import { useMemo, useState, type FormEvent } from "react";
import {
  CalendarPlus,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import type { BedOut, BedStatus, WardOut } from "../../types/api";
import {
  BED_STATUS_LABELS,
  BED_STATUS_ORDER,
  BED_STATUS_TEXT_STYLES,
} from "../../utils/clinical";
import { Modal } from "../ui/Modal";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { EmptyState, ErrorBanner, SkeletonRows } from "../ui/StateViews";
import type { ReservationDraft } from "../modals/ReservationModal";

interface BedsAndWardsViewProps {
  onOpenReservation: (draft: ReservationDraft) => void;
}

const QUICK_BED_STATUSES: BedStatus[] = [
  "FREE",
  "OCCUPIED",
  "CLEANING",
  "CLOSED",
];

export function BedsAndWardsView({ onOpenReservation }: BedsAndWardsViewProps) {
  const { canOperate, canAdminHospital } = useAuth();
  const {
    wards,
    beds,
    isLoadingCore,
    loadError,
    refreshAll,
    upsertWard,
    removeWard,
    upsertBed,
    removeBed,
  } = useClinicalData();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<"beds" | "wards">("beds");
  const [wardFilter, setWardFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<BedStatus | "">("");
  const [search, setSearch] = useState<string>("");
  const [busyBedId, setBusyBedId] = useState<string | null>(null);

  // Modales Bed
  const [bedModalOpen, setBedModalOpen] = useState(false);
  const [editingBed, setEditingBed] = useState<BedOut | null>(null);
  const [bedName, setBedName] = useState("");
  const [bedWardId, setBedWardId] = useState("");
  const [bedRoom, setBedRoom] = useState("");
  const [bedInitialStatus, setBedInitialStatus] = useState<BedStatus>("FREE");
  const [bedFormError, setBedFormError] = useState<string | null>(null);
  const [isSavingBed, setIsSavingBed] = useState(false);

  // Modales Ward
  const [wardModalOpen, setWardModalOpen] = useState(false);
  const [editingWard, setEditingWard] = useState<WardOut | null>(null);
  const [wardName, setWardName] = useState("");
  const [wardDesc, setWardDesc] = useState("");
  const [wardFormError, setWardFormError] = useState<string | null>(null);
  const [isSavingWard, setIsSavingWard] = useState(false);

  // Suppression
  const [deleteTarget, setDeleteTarget] = useState<
    | { kind: "bed"; item: BedOut }
    | { kind: "ward"; item: WardOut }
    | null
  >(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const wardNameById = useMemo(() => {
    const map = new Map<string, string>();
    for (const w of wards) {
      map.set(w.id, w.name);
    }
    return map;
  }, [wards]);

  const bedCountByWard = useMemo(() => {
    const counts = new Map<string, { total: number; free: number }>();
    for (const b of beds) {
      if (!b.ward_id) continue;
      const cur = counts.get(b.ward_id) ?? { total: 0, free: 0 };
      cur.total += 1;
      if (b.status === "FREE") cur.free += 1;
      counts.set(b.ward_id, cur);
    }
    return counts;
  }, [beds]);

  const filteredBeds = useMemo(() => {
    const q = search.trim().toLowerCase();
    return beds.filter((bed) => {
      if (wardFilter && bed.ward_id !== wardFilter) return false;
      if (statusFilter && bed.status !== statusFilter) return false;
      if (q) {
        const wName =
          bed.ward_name ?? (bed.ward_id ? wardNameById.get(bed.ward_id) : "") ?? "";
        const hay = `${bed.name} ${bed.room_number ?? ""} ${wName}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [beds, wardFilter, statusFilter, search, wardNameById]);

  const handleQuickStatus = async (bed: BedOut, nextStatus: BedStatus) => {
    if (!canOperate || bed.status === nextStatus) return;
    setBusyBedId(bed.id);
    try {
      const updated = await api.updateBedStatus(bed.id, { status: nextStatus });
      upsertBed(updated);
      pushToast({
        tone: "success",
        title: `${bed.name} → ${BED_STATUS_LABELS[nextStatus]}`,
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Changement de statut impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyBedId(null);
    }
  };

  const openCreateBed = () => {
    setEditingBed(null);
    setBedName("");
    setBedWardId(wardFilter || wards[0]?.id || "");
    setBedRoom("");
    setBedInitialStatus("FREE");
    setBedFormError(null);
    setBedModalOpen(true);
  };

  const openEditBed = (bed: BedOut) => {
    setEditingBed(bed);
    setBedName(bed.name);
    setBedWardId(bed.ward_id ?? "");
    setBedRoom(bed.room_number ?? "");
    setBedInitialStatus(bed.status);
    setBedFormError(null);
    setBedModalOpen(true);
  };

  const handleSaveBed = async (e: FormEvent) => {
    e.preventDefault();
    if (!bedName.trim()) {
      setBedFormError("Le nom du lit est requis.");
      return;
    }
    if (!bedWardId) {
      setBedFormError("Veuillez sélectionner un service hospitalier.");
      return;
    }

    setBedFormError(null);
    setIsSavingBed(true);
    try {
      if (editingBed) {
        const updated = await api.updateBed(editingBed.id, {
          name: bedName.trim(),
          ward_id: bedWardId,
          room_number: bedRoom.trim() || null,
        });
        upsertBed(updated);
        pushToast({ tone: "success", title: `Lit « ${updated.name} » mis à jour` });
      } else {
        const created = await api.createBed({
          name: bedName.trim(),
          ward_id: bedWardId,
          room_number: bedRoom.trim() || null,
          status: bedInitialStatus,
        });
        upsertBed(created);
        pushToast({ tone: "success", title: `Lit « ${created.name} » créé` });
      }
      setBedModalOpen(false);
    } catch (err) {
      setBedFormError(
        err instanceof ApiError ? err.message : "Erreur lors de l'enregistrement."
      );
    } finally {
      setIsSavingBed(false);
    }
  };

  const openCreateWard = () => {
    setEditingWard(null);
    setWardName("");
    setWardDesc("");
    setWardFormError(null);
    setWardModalOpen(true);
  };

  const openEditWard = (ward: WardOut) => {
    setEditingWard(ward);
    setWardName(ward.name);
    setWardDesc(ward.description ?? "");
    setWardFormError(null);
    setWardModalOpen(true);
  };

  const handleSaveWard = async (e: FormEvent) => {
    e.preventDefault();
    if (!wardName.trim()) {
      setWardFormError("Le nom du service est requis.");
      return;
    }

    setWardFormError(null);
    setIsSavingWard(true);
    try {
      if (editingWard) {
        const updated = await api.updateWard(editingWard.id, {
          name: wardName.trim(),
          description: wardDesc.trim() || null,
        });
        upsertWard(updated);
        pushToast({
          tone: "success",
          title: `Service « ${updated.name} » mis à jour`,
        });
      } else {
        const created = await api.createWard({
          name: wardName.trim(),
          description: wardDesc.trim() || null,
        });
        upsertWard(created);
        pushToast({ tone: "success", title: `Service « ${created.name} » créé` });
      }
      setWardModalOpen(false);
    } catch (err) {
      setWardFormError(
        err instanceof ApiError ? err.message : "Erreur lors de l'enregistrement."
      );
    } finally {
      setIsSavingWard(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      if (deleteTarget.kind === "bed") {
        await api.deleteBed(deleteTarget.item.id);
        removeBed(deleteTarget.item.id);
        pushToast({
          tone: "success",
          title: `Lit « ${deleteTarget.item.name} » supprimé`,
        });
      } else {
        await api.deleteWard(deleteTarget.item.id);
        removeWard(deleteTarget.item.id);
        pushToast({
          tone: "success",
          title: `Service « ${deleteTarget.item.name} » supprimé`,
        });
      }
      setDeleteTarget(null);
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Suppression refusée",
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
            Lits &amp; Services hospitaliers
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Transition de statut en un clic, réservation d&apos;admission et
            organisation des unités de soins.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Onglets */}
          <div className="flex items-center gap-1 rounded-lg bg-slate-200/70 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setActiveTab("beds")}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                activeTab === "beds"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Lits ({beds.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("wards")}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                activeTab === "wards"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Services ({wards.length})
            </button>
          </div>

          {canAdminHospital && (
            <button
              type="button"
              onClick={activeTab === "beds" ? openCreateBed : openCreateWard}
              className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white transition-colors hover:bg-teal-800 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              <Plus className="h-4 w-4" />
              {activeTab === "beds" ? "Ajouter un lit" : "Ajouter un service"}
            </button>
          )}
        </div>
      </div>

      {loadError && (
        <ErrorBanner message={loadError} onRetry={() => void refreshAll()} />
      )}

      {isLoadingCore ? (
        <SkeletonRows rows={5} />
      ) : activeTab === "beds" ? (
        <>
          {/* Filters Toolbar */}
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Rechercher un lit, une chambre ou un service…"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <select
              aria-label="Filtrer par service"
              value={wardFilter}
              onChange={(e) => setWardFilter(e.target.value)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            >
              <option value="">Tous les services</option>
              {wards.map((ward) => (
                <option key={ward.id} value={ward.id}>
                  {ward.name}
                </option>
              ))}
            </select>

            <div className="flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
              <button
                type="button"
                onClick={() => setStatusFilter("")}
                className={`h-8 rounded-md px-2.5 text-xs font-medium transition-colors whitespace-nowrap ${
                  statusFilter === ""
                    ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                Tous
              </button>
              {BED_STATUS_ORDER.map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setStatusFilter(st)}
                  className={`h-8 rounded-md px-2.5 text-xs font-medium transition-colors whitespace-nowrap ${
                    statusFilter === st
                      ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                  }`}
                >
                  {BED_STATUS_LABELS[st]}
                </button>
              ))}
            </div>
          </div>

          {/* Beds Grid */}
          {filteredBeds.length === 0 ? (
            <EmptyState
              title="Aucun lit trouvé"
              description={
                beds.length === 0
                  ? wards.length === 0
                    ? "Commencez par créer un service hospitalier, puis rattachez-y des lits."
                    : "Aucun lit n'est encore enregistré dans cet établissement."
                  : "Aucun lit ne correspond aux filtres actifs."
              }
              action={
                canAdminHospital && beds.length === 0 ? (
                  <button
                    type="button"
                    onClick={wards.length === 0 ? openCreateWard : openCreateBed}
                    className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
                  >
                    <Plus className="h-4 w-4" />
                    {wards.length === 0
                      ? "Créer un premier service"
                      : "Ajouter un premier lit"}
                  </button>
                ) : undefined
              }
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {filteredBeds.map((bed) => {
                const resolvedWard =
                  bed.ward_name ??
                  (bed.ward_id ? wardNameById.get(bed.ward_id) : null) ??
                  "Service non assigné";
                const isBusy = busyBedId === bed.id;

                return (
                  <article
                    key={bed.id}
                    className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <h3 className="truncate text-base font-semibold text-slate-900 dark:text-slate-100">
                            {bed.name}
                          </h3>
                          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                            <span>{resolvedWard}</span>
                            {bed.room_number && (
                              <>
                                <span aria-hidden="true"> · </span>
                                <span className="font-mono">
                                  Ch. {bed.room_number}
                                </span>
                              </>
                            )}
                          </p>
                        </div>

                        <span
                          className={`shrink-0 text-xs font-semibold ${BED_STATUS_TEXT_STYLES[bed.status]}`}
                        >
                          {BED_STATUS_LABELS[bed.status]}
                        </span>
                      </div>

                      {/* Actions rapides statut 1 clic (STAFF_MANAGER+) */}
                      {canOperate && (
                        <div className="mt-4 grid grid-cols-2 gap-1.5 sm:grid-cols-4">
                          {QUICK_BED_STATUSES.map((st) => {
                            const active = bed.status === st;
                            return (
                              <button
                                key={st}
                                type="button"
                                disabled={isBusy || active}
                                onClick={() => void handleQuickStatus(bed, st)}
                                className={`h-9 rounded-lg border px-2 text-xs font-medium transition-colors whitespace-nowrap ${
                                  active
                                    ? "border-teal-700 bg-teal-700 text-white dark:border-teal-500 dark:bg-teal-600"
                                    : "border-slate-200 bg-slate-50 text-slate-700 hover:border-slate-300 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:bg-slate-800"
                                }`}
                              >
                                {BED_STATUS_LABELS[st]}
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>

                    {/* Footer actions */}
                    {(canOperate || canAdminHospital) && (
                      <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
                        {canOperate ? (
                          <button
                            type="button"
                            disabled={bed.status !== "FREE" || isBusy}
                            onClick={() =>
                              onOpenReservation({
                                resourceType: "BED",
                                targetFhirId: bed.id,
                                targetLabel: `${bed.name} (${resolvedWard})`,
                              })
                            }
                            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-800 transition-colors hover:border-teal-600 hover:text-teal-700 disabled:cursor-not-allowed disabled:opacity-40 whitespace-nowrap dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:border-teal-500 dark:hover:text-teal-400"
                          >
                            <CalendarPlus className="h-3.5 w-3.5" />
                            Réserver
                          </button>
                        ) : (
                          <span />
                        )}

                        {canAdminHospital && (
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => openEditBed(bed)}
                              title="Modifier ce lit"
                              className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setDeleteTarget({ kind: "bed", item: bed })
                              }
                              title="Supprimer ce lit"
                              className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-rose-50 hover:text-rose-700 dark:text-slate-400 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </>
      ) : (
        /* Onglet Services Hospitaliers */
        <>
          {wards.length === 0 ? (
            <EmptyState
              title="Aucun service configuré"
              description="Les services hospitaliers (Réanimation, Urgences, Cardiologie…) structurent l'affectation des lits et des équipements."
              action={
                canAdminHospital ? (
                  <button
                    type="button"
                    onClick={openCreateWard}
                    className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
                  >
                    <Plus className="h-4 w-4" />
                    Créer un service
                  </button>
                ) : undefined
              }
            />
          ) : (
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <tr>
                    <th className="px-5 py-3">Service</th>
                    <th className="px-5 py-3">Description</th>
                    <th className="px-5 py-3 text-right">Lits libres / Total</th>
                    {canAdminHospital && (
                      <th className="px-5 py-3 text-right">Actions</th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {wards.map((ward) => {
                    const stats = bedCountByWard.get(ward.id) ?? {
                      total: 0,
                      free: 0,
                    };
                    return (
                      <tr
                        key={ward.id}
                        className="transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                      >
                        <td className="px-5 py-3.5 font-medium text-slate-900 dark:text-slate-100">
                          <button
                            type="button"
                            onClick={() => {
                              setWardFilter(ward.id);
                              setActiveTab("beds");
                            }}
                            className="text-left hover:text-teal-700 dark:hover:text-teal-400"
                          >
                            {ward.name}
                          </button>
                        </td>
                        <td className="px-5 py-3.5 text-slate-600 dark:text-slate-400">
                          {ward.description || "—"}
                        </td>
                        <td className="px-5 py-3.5 text-right font-mono tabular-nums">
                          <span className="font-semibold text-emerald-700 dark:text-emerald-400">
                            {stats.free}
                          </span>
                          <span className="text-slate-400"> / {stats.total}</span>
                        </td>
                        {canAdminHospital && (
                          <td className="px-5 py-3.5 text-right">
                            <div className="inline-flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => openEditWard(ward)}
                                title="Modifier ce service"
                                className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setDeleteTarget({ kind: "ward", item: ward })
                                }
                                title="Supprimer ce service"
                                className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700 dark:text-slate-400 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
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
        </>
      )}

      {/* Modale Lit (Création / Édition) */}
      <Modal
        open={bedModalOpen}
        onClose={() => setBedModalOpen(false)}
        title={editingBed ? `Modifier ${editingBed.name}` : "Nouveau lit"}
      >
        <form onSubmit={handleSaveBed} className="space-y-4">
          {bedFormError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {bedFormError}
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Identifiant / Nom du lit *
            </label>
            <input
              type="text"
              required
              maxLength={255}
              value={bedName}
              onChange={(e) => setBedName(e.target.value)}
              placeholder="ex. Lit R-04"
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Service hospitalier *
              </label>
              <select
                required
                value={bedWardId}
                onChange={(e) => setBedWardId(e.target.value)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="">Sélectionner un service…</option>
                {wards.map((ward) => (
                  <option key={ward.id} value={ward.id}>
                    {ward.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Numéro de chambre
              </label>
              <input
                type="text"
                maxLength={64}
                value={bedRoom}
                onChange={(e) => setBedRoom(e.target.value)}
                placeholder="ex. 204-A"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          {!editingBed && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Statut initial
              </label>
              <select
                value={bedInitialStatus}
                onChange={(e) => setBedInitialStatus(e.target.value as BedStatus)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                {BED_STATUS_ORDER.map((st) => (
                  <option key={st} value={st}>
                    {BED_STATUS_LABELS[st]}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setBedModalOpen(false)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSavingBed}
              className="h-10 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              {isSavingBed ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modale Service (Création / Édition) */}
      <Modal
        open={wardModalOpen}
        onClose={() => setWardModalOpen(false)}
        title={
          editingWard
            ? `Modifier « ${editingWard.name} »`
            : "Nouveau service hospitalier"
        }
      >
        <form onSubmit={handleSaveWard} className="space-y-4">
          {wardFormError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {wardFormError}
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Nom du service *
            </label>
            <input
              type="text"
              required
              maxLength={255}
              value={wardName}
              onChange={(e) => setWardName(e.target.value)}
              placeholder="ex. Réanimation Polyvalente"
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Description
            </label>
            <textarea
              rows={3}
              maxLength={500}
              value={wardDesc}
              onChange={(e) => setWardDesc(e.target.value)}
              placeholder="Localisation, spécialité ou capacité cible…"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setWardModalOpen(false)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSavingWard}
              className="h-10 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              {isSavingWard ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Confirmation Suppression */}
      <ConfirmDialog
        open={deleteTarget !== null}
        destructive
        isSubmitting={isDeleting}
        title={
          deleteTarget?.kind === "ward"
            ? "Supprimer ce service ?"
            : "Supprimer ce lit ?"
        }
        message={
          deleteTarget?.kind === "ward"
            ? `Confirmez-vous la suppression définitive du service « ${deleteTarget.item.name} » ? (Refusé si des lits y sont encore rattachés.)`
            : deleteTarget
              ? `Confirmez-vous la suppression définitive du lit « ${deleteTarget.item.name} » ?`
              : ""
        }
        confirmLabel="Supprimer"
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

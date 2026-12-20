import { useMemo, useState, type FormEvent } from "react";
import {
  CalendarPlus,
  Check,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import type {
  OxygenDeviceOut,
  OxygenDeviceStatus,
  OxygenDeviceType,
} from "../../types/api";
import {
  OXYGEN_STATUS_LABELS,
  OXYGEN_STATUS_ORDER,
  OXYGEN_STATUS_SHORT_LABELS,
  OXYGEN_STATUS_TEXT_STYLES,
  OXYGEN_TYPE_LABELS,
  OXYGEN_TYPE_ORDER,
} from "../../utils/clinical";
import { Modal } from "../ui/Modal";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { EmptyState, ErrorBanner, SkeletonRows } from "../ui/StateViews";
import type { ReservationDraft } from "../modals/ReservationModal";

interface OxygenViewProps {
  onOpenReservation: (draft: ReservationDraft) => void;
}

const QUICK_OXYGEN_STATUSES: OxygenDeviceStatus[] = [
  "AVAILABLE",
  "IN_USE",
  "MAINTENANCE",
  "OUT_OF_SERVICE",
];

export function OxygenView({ onOpenReservation }: OxygenViewProps) {
  const { canOperate, canAdminHospital } = useAuth();
  const {
    wards,
    oxygen,
    isLoadingCore,
    loadError,
    refreshAll,
    upsertOxygen,
    removeOxygen,
  } = useClinicalData();
  const { pushToast } = useToast();

  const [wardFilter, setWardFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState<OxygenDeviceType | "">("");
  const [statusFilter, setStatusFilter] = useState<OxygenDeviceStatus | "">("");
  const [search, setSearch] = useState("");
  const [busyDeviceId, setBusyDeviceId] = useState<string | null>(null);
  const [levelDrafts, setLevelDrafts] = useState<Record<string, number>>({});

  // Modal Create/Edit
  const [modalOpen, setModalOpen] = useState(false);
  const [editingDevice, setEditingDevice] = useState<OxygenDeviceOut | null>(
    null
  );
  const [name, setName] = useState("");
  const [deviceType, setDeviceType] = useState<OxygenDeviceType>("CONCENTRATOR");
  const [serialNumber, setSerialNumber] = useState("");
  const [wardId, setWardId] = useState("");
  const [initialStatus, setInitialStatus] =
    useState<OxygenDeviceStatus>("AVAILABLE");
  const [levelInput, setLevelInput] = useState<string>("100");
  const [formError, setFormError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  // Delete confirmation
  const [deleteTarget, setDeleteTarget] = useState<OxygenDeviceOut | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const wardNameById = useMemo(() => {
    const map = new Map<string, string>();
    for (const w of wards) map.set(w.id, w.name);
    return map;
  }, [wards]);

  const filteredDevices = useMemo(() => {
    const q = search.trim().toLowerCase();
    return oxygen.filter((dev) => {
      if (wardFilter && dev.ward_id !== wardFilter) return false;
      if (typeFilter && dev.device_type !== typeFilter) return false;
      if (statusFilter && dev.status !== statusFilter) return false;
      if (q) {
        const wName =
          dev.ward_name ?? (dev.ward_id ? wardNameById.get(dev.ward_id) : "") ?? "";
        const hay = `${dev.name} ${dev.serial_number ?? ""} ${wName}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [oxygen, wardFilter, typeFilter, statusFilter, search, wardNameById]);

  const handleUpdateStatusAndLevel = async (
    device: OxygenDeviceOut,
    nextStatus: OxygenDeviceStatus,
    nextLevel: number | null
  ) => {
    if (!canOperate) return;
    setBusyDeviceId(device.id);
    try {
      const updated = await api.updateOxygenStatus(device.id, {
        status: nextStatus,
        level_percent: nextLevel,
      });
      upsertOxygen(updated);
      setLevelDrafts((prev) => {
        const copy = { ...prev };
        delete copy[device.id];
        return copy;
      });
      pushToast({
        tone: "success",
        title: `${device.name} mis à jour`,
        description: `${OXYGEN_STATUS_LABELS[nextStatus]}${
          updated.level_percent != null ? ` · ${updated.level_percent}%` : ""
        }`,
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Mise à jour oxygène impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyDeviceId(null);
    }
  };

  const openCreateModal = () => {
    setEditingDevice(null);
    setName("");
    setDeviceType("CONCENTRATOR");
    setSerialNumber("");
    setWardId(wardFilter || "");
    setInitialStatus("AVAILABLE");
    setLevelInput("100");
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (dev: OxygenDeviceOut) => {
    setEditingDevice(dev);
    setName(dev.name);
    setDeviceType(dev.device_type);
    setSerialNumber(dev.serial_number ?? "");
    setWardId(dev.ward_id ?? "");
    setInitialStatus(dev.status);
    setLevelInput(dev.level_percent != null ? String(dev.level_percent) : "");
    setFormError(null);
    setModalOpen(true);
  };

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Le nom de l'équipement est requis.");
      return;
    }

    let parsedLevel: number | null = null;
    if (levelInput.trim() !== "") {
      const n = Number.parseInt(levelInput, 10);
      if (Number.isNaN(n) || n < 0 || n > 100) {
        setFormError("Le niveau d'oxygène doit être compris entre 0 et 100%.");
        return;
      }
      parsedLevel = n;
    }

    setFormError(null);
    setIsSaving(true);
    try {
      if (editingDevice) {
        const updated = await api.updateOxygen(editingDevice.id, {
          name: name.trim(),
          device_type: deviceType,
          serial_number: serialNumber.trim() || null,
          ward_id: wardId || null,
          level_percent: parsedLevel,
        });
        upsertOxygen(updated);
        pushToast({
          tone: "success",
          title: `Équipement « ${updated.name} » mis à jour`,
        });
      } else {
        const created = await api.createOxygen({
          name: name.trim(),
          device_type: deviceType,
          serial_number: serialNumber.trim() || null,
          ward_id: wardId || null,
          status: initialStatus,
          level_percent: parsedLevel,
        });
        upsertOxygen(created);
        pushToast({
          tone: "success",
          title: `Équipement « ${created.name} » ajouté`,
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
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await api.deleteOxygen(deleteTarget.id);
      removeOxygen(deleteTarget.id);
      pushToast({
        tone: "success",
        title: `Équipement « ${deleteTarget.name} » supprimé`,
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
            Gestion Oxygène
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Concentrateurs, bouteilles O₂ et ventilateurs : ajustement rapide du
            statut et du niveau de remplissage.
          </p>
        </div>

        {canAdminHospital && (
          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white transition-colors hover:bg-teal-800 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
          >
            <Plus className="h-4 w-4" />
            Ajouter un équipement
          </button>
        )}
      </div>

      {loadError && (
        <ErrorBanner message={loadError} onRetry={() => void refreshAll()} />
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="relative min-w-[200px] flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Rechercher par nom, n° de série ou service…"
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

        <select
          aria-label="Filtrer par type d'équipement"
          value={typeFilter}
          onChange={(e) =>
            setTypeFilter(e.target.value as OxygenDeviceType | "")
          }
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">Tous les types</option>
          {OXYGEN_TYPE_ORDER.map((t) => (
            <option key={t} value={t}>
              {OXYGEN_TYPE_LABELS[t]}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrer par statut"
          value={statusFilter}
          onChange={(e) =>
            setStatusFilter(e.target.value as OxygenDeviceStatus | "")
          }
          className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">Tous les statuts</option>
          {OXYGEN_STATUS_ORDER.map((st) => (
            <option key={st} value={st}>
              {OXYGEN_STATUS_LABELS[st]}
            </option>
          ))}
        </select>
      </div>

      {/* Device Grid */}
      {isLoadingCore ? (
        <SkeletonRows rows={4} />
      ) : filteredDevices.length === 0 ? (
        <EmptyState
          title="Aucun équipement d'oxygène trouvé"
          description={
            oxygen.length === 0
              ? "Ajoutez vos concentrateurs, bouteilles et ventilateurs pour suivre leur disponibilité et leur niveau en temps réel."
              : "Aucun équipement ne correspond aux filtres sélectionnés."
          }
          action={
            canAdminHospital && oxygen.length === 0 ? (
              <button
                type="button"
                onClick={openCreateModal}
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
              >
                <Plus className="h-4 w-4" />
                Ajouter un premier équipement
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filteredDevices.map((dev) => {
            const resolvedWard =
              dev.ward_name ??
              (dev.ward_id ? wardNameById.get(dev.ward_id) : null) ??
              "Stock central";
            const isBusy = busyDeviceId === dev.id;
            const draftLevel = levelDrafts[dev.id];
            const currentLevel: number =
              draftLevel !== undefined ? draftLevel : (dev.level_percent ?? 100);
            const hasLevelDraft =
              draftLevel !== undefined && draftLevel !== dev.level_percent;
            const levelBarColor =
              currentLevel <= 15
                ? "bg-rose-600 dark:bg-rose-500"
                : currentLevel <= 35
                  ? "bg-amber-500 dark:bg-amber-400"
                  : "bg-emerald-600 dark:bg-emerald-500";

            return (
              <article
                key={dev.id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="truncate text-base font-semibold text-slate-900 dark:text-slate-100">
                        {dev.name}
                      </h3>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                        <span>{OXYGEN_TYPE_LABELS[dev.device_type]}</span>
                        <span aria-hidden="true"> · </span>
                        <span>{resolvedWard}</span>
                        {dev.serial_number && (
                          <>
                            <span aria-hidden="true"> · </span>
                            <span className="font-mono">
                              #{dev.serial_number}
                            </span>
                          </>
                        )}
                      </p>
                    </div>
                    <span
                      className={`shrink-0 text-xs font-semibold ${OXYGEN_STATUS_TEXT_STYLES[dev.status]}`}
                    >
                      {OXYGEN_STATUS_SHORT_LABELS[dev.status]}
                    </span>
                  </div>

                  {/* Niveau O2 (barre + slider interactif 0-100%) */}
                  <div className="mt-4 space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-500 dark:text-slate-400">
                        Niveau O₂
                      </span>
                      <span className="font-mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                        {dev.level_percent == null && !hasLevelDraft
                          ? "Non mesuré"
                          : `${currentLevel}%`}
                      </span>
                    </div>

                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                      <div
                        className={`h-full transition-all ${levelBarColor}`}
                        style={{
                          width: `${
                            dev.level_percent == null && !hasLevelDraft
                              ? 0
                              : currentLevel
                          }%`,
                        }}
                      />
                    </div>

                    {canOperate && (
                      <div className="flex items-center gap-2 pt-1">
                        <input
                          type="range"
                          min={0}
                          max={100}
                          step={5}
                          disabled={isBusy}
                          aria-label={`Niveau d'oxygène de ${dev.name}`}
                          value={currentLevel}
                          onChange={(e) =>
                            setLevelDrafts((prev) => ({
                              ...prev,
                              [dev.id]: Number.parseInt(e.target.value, 10),
                            }))
                          }
                          className="h-2 flex-1 cursor-pointer accent-teal-700 dark:accent-teal-500"
                        />
                        {hasLevelDraft && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() =>
                              void handleUpdateStatusAndLevel(
                                dev,
                                dev.status,
                                currentLevel
                              )
                            }
                            className="inline-flex h-8 items-center gap-1 rounded-md bg-teal-700 px-2.5 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-50 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
                          >
                            <Check className="h-3.5 w-3.5" />
                            Appliquer
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Transitions rapides de statut (STAFF_MANAGER+) */}
                  {canOperate && (
                    <div className="mt-4 grid grid-cols-2 gap-1.5">
                      {QUICK_OXYGEN_STATUSES.map((st) => {
                        const active = dev.status === st;
                        return (
                          <button
                            key={st}
                            type="button"
                            disabled={isBusy || active}
                            onClick={() =>
                              void handleUpdateStatusAndLevel(
                                dev,
                                st,
                                hasLevelDraft
                                  ? currentLevel
                                  : (dev.level_percent ?? null)
                              )
                            }
                            className={`h-9 rounded-lg border px-2 text-xs font-medium transition-colors whitespace-nowrap ${
                              active
                                ? "border-teal-700 bg-teal-700 text-white dark:border-teal-500 dark:bg-teal-600"
                                : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:bg-slate-800"
                            }`}
                          >
                            {OXYGEN_STATUS_SHORT_LABELS[st]}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Footer */}
                {(canOperate || canAdminHospital) && (
                  <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
                    {canOperate ? (
                      <button
                        type="button"
                        disabled={dev.status !== "AVAILABLE" || isBusy}
                        onClick={() =>
                          onOpenReservation({
                            resourceType: "OXYGEN",
                            targetFhirId: dev.id,
                            targetLabel: `${dev.name} (${OXYGEN_TYPE_LABELS[dev.device_type]})`,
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
                          onClick={() => openEditModal(dev)}
                          title="Modifier cet équipement"
                          className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(dev)}
                          title="Supprimer cet équipement"
                          className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700 dark:text-slate-400 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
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

      {/* Modal Create/Edit Oxygen */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={
          editingDevice
            ? `Modifier « ${editingDevice.name} »`
            : "Nouvel équipement d'oxygène"
        }
      >
        <form onSubmit={handleSave} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {formError}
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Nom / Repère *
            </label>
            <input
              type="text"
              required
              maxLength={255}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="ex. Ventilateur ICU-02"
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Catégorie *
              </label>
              <select
                value={deviceType}
                onChange={(e) =>
                  setDeviceType(e.target.value as OxygenDeviceType)
                }
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                {OXYGEN_TYPE_ORDER.map((t) => (
                  <option key={t} value={t}>
                    {OXYGEN_TYPE_LABELS[t]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Numéro de série
              </label>
              <input
                type="text"
                maxLength={128}
                value={serialNumber}
                onChange={(e) => setSerialNumber(e.target.value)}
                placeholder="ex. O2-SN-9482"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Service d&apos;affectation
              </label>
              <select
                value={wardId}
                onChange={(e) => setWardId(e.target.value)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="">Stock central (non affecté)</option>
                {wards.map((ward) => (
                  <option key={ward.id} value={ward.id}>
                    {ward.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Niveau O₂ (0–100%)
              </label>
              <input
                type="number"
                min={0}
                max={100}
                value={levelInput}
                onChange={(e) => setLevelInput(e.target.value)}
                placeholder="100"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm tabular-nums text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          {!editingDevice && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Statut initial
              </label>
              <select
                value={initialStatus}
                onChange={(e) =>
                  setInitialStatus(e.target.value as OxygenDeviceStatus)
                }
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                {OXYGEN_STATUS_ORDER.map((st) => (
                  <option key={st} value={st}>
                    {OXYGEN_STATUS_LABELS[st]}
                  </option>
                ))}
              </select>
            </div>
          )}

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

      {/* Delete Confirm */}
      <ConfirmDialog
        open={deleteTarget !== null}
        destructive
        isSubmitting={isDeleting}
        title="Supprimer cet équipement d'oxygène ?"
        message={
          deleteTarget
            ? `Confirmez-vous la suppression définitive de « ${deleteTarget.name} » ?`
            : ""
        }
        confirmLabel="Supprimer"
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

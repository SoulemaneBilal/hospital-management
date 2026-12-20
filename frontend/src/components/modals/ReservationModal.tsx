import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Modal } from "../ui/Modal";
import { api, ApiError } from "../../services/api";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { useToast } from "../../context/ToastContext";
import type { ReservableResourceType } from "../../types/api";
import {
  BLOOD_COMPONENT_SHORT,
  OXYGEN_TYPE_LABELS,
  RESOURCE_TYPE_LABELS,
} from "../../utils/clinical";

export interface ReservationDraft {
  resourceType: ReservableResourceType;
  targetFhirId?: string;
  targetLabel?: string;
  maxBloodQuantity?: number;
}

interface ReservationModalProps {
  open: boolean;
  initialDraft?: ReservationDraft | null;
  onClose: () => void;
}

export function ReservationModal({
  open,
  initialDraft,
  onClose,
}: ReservationModalProps) {
  const { beds, oxygen, blood, upsertReservation, refreshAll } =
    useClinicalData();
  const { pushToast } = useToast();

  const [resourceType, setResourceType] = useState<ReservableResourceType>(
    initialDraft?.resourceType ?? "BED"
  );
  const [targetFhirId, setTargetFhirId] = useState<string>(
    initialDraft?.targetFhirId ?? ""
  );
  const [quantity, setQuantity] = useState<number>(1);
  const [reservedFor, setReservedFor] = useState<string>("");
  const [reason, setReason] = useState<string>("");
  const [expiresAtLocal, setExpiresAtLocal] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  const isLockedTarget = Boolean(initialDraft?.targetFhirId);

  useEffect(() => {
    if (!open) return;
    setResourceType(initialDraft?.resourceType ?? "BED");
    setTargetFhirId(initialDraft?.targetFhirId ?? "");
    setQuantity(1);
    setReservedFor("");
    setReason("");
    setExpiresAtLocal("");
    setError(null);
  }, [open, initialDraft]);

  // Pour BED ou OXYGEN, verrouiller strictement quantity = 1 (contrainte 422 backend)
  const isQuantityLocked = resourceType !== "BLOOD";

  useEffect(() => {
    if (isQuantityLocked) {
      setQuantity(1);
    }
  }, [isQuantityLocked]);

  const availableBeds = useMemo(
    () => beds.filter((b) => b.status === "FREE"),
    [beds]
  );
  const availableOxygen = useMemo(
    () => oxygen.filter((o) => o.status === "AVAILABLE"),
    [oxygen]
  );
  const availableBlood = useMemo(
    () => blood.filter((b) => b.status === "AVAILABLE" && b.quantity > 0),
    [blood]
  );

  const selectedBloodProduct = useMemo(() => {
    if (resourceType !== "BLOOD") return null;
    return blood.find((b) => b.id === targetFhirId) ?? null;
  }, [blood, resourceType, targetFhirId]);

  const maxBloodQty =
    selectedBloodProduct?.quantity ?? initialDraft?.maxBloodQuantity ?? 1;

  useEffect(() => {
    if (resourceType === "BLOOD" && quantity > maxBloodQty && maxBloodQty > 0) {
      setQuantity(maxBloodQty);
    }
  }, [resourceType, maxBloodQty, quantity]);

  const handleResourceTypeChange = (nextType: ReservableResourceType) => {
    setResourceType(nextType);
    setTargetFhirId("");
    setQuantity(1);
    setError(null);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!targetFhirId) {
      setError("Veuillez sélectionner une ressource cible disponible.");
      return;
    }
    const trimmedFor = reservedFor.trim();
    if (!trimmedFor) {
      setError("Veuillez indiquer le bénéficiaire ou le patient.");
      return;
    }

    const finalQty = isQuantityLocked ? 1 : quantity;
    if (resourceType === "BLOOD") {
      if (finalQty < 1 || (selectedBloodProduct && finalQty > selectedBloodProduct.quantity)) {
        setError(
          `La quantité doit être comprise entre 1 et ${maxBloodQty} unité(s) disponible(s).`
        );
        return;
      }
    }

    let expiresAtIso: string | null = null;
    if (expiresAtLocal) {
      const parsed = new Date(expiresAtLocal);
      if (Number.isNaN(parsed.getTime())) {
        setError("Date d'expiration invalide.");
        return;
      }
      expiresAtIso = parsed.toISOString();
    }

    setError(null);
    setIsSubmitting(true);
    try {
      const created = await api.createReservation({
        resource_type: resourceType,
        target_fhir_id: targetFhirId,
        quantity: finalQty,
        reserved_for: trimmedFor,
        reason: reason.trim() || null,
        expires_at: expiresAtIso,
      });
      upsertReservation(created);
      // Rafraîchit également le statut de la ressource cible passée en RESERVED
      void refreshAll();
      pushToast({
        tone: "success",
        title: "Réservation enregistrée",
        description: `${RESOURCE_TYPE_LABELS[resourceType]} réservé pour ${created.reserved_for}.`,
      });
      onClose();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Impossible de créer la réservation."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Créer une réservation temporaire"
      subtitle={
        initialDraft?.targetLabel
          ? `Ressource sélectionnée : ${initialDraft.targetLabel}`
          : "Bloque temporairement une ressource clinique disponible avant admission ou délivrance."
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
            {error}
          </div>
        )}

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
            Type de ressource
          </label>
          <div className="grid grid-cols-3 gap-1.5 rounded-lg bg-slate-100 p-1 dark:bg-slate-800/80">
            {(["BED", "OXYGEN", "BLOOD"] as ReservableResourceType[]).map(
              (type) => (
                <button
                  key={type}
                  type="button"
                  disabled={isLockedTarget}
                  onClick={() => handleResourceTypeChange(type)}
                  className={`h-9 rounded-md text-xs font-medium transition-colors whitespace-nowrap ${
                    resourceType === type
                      ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                      : "text-slate-600 hover:text-slate-900 disabled:opacity-50 dark:text-slate-400 dark:hover:text-slate-200"
                  }`}
                >
                  {RESOURCE_TYPE_LABELS[type]}
                </button>
              )
            )}
          </div>
        </div>

        {!isLockedTarget && (
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Ressource disponible *
            </label>
            <select
              required
              value={targetFhirId}
              onChange={(e) => setTargetFhirId(e.target.value)}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            >
              <option value="">Sélectionner une ressource…</option>
              {resourceType === "BED" &&
                availableBeds.map((bed) => (
                  <option key={bed.id} value={bed.id}>
                    {bed.name}
                    {bed.ward_name ? ` — ${bed.ward_name}` : ""}
                    {bed.room_number ? ` (Ch. ${bed.room_number})` : ""}
                  </option>
                ))}
              {resourceType === "OXYGEN" &&
                availableOxygen.map((dev) => (
                  <option key={dev.id} value={dev.id}>
                    {dev.name} — {OXYGEN_TYPE_LABELS[dev.device_type]}
                    {dev.level_percent != null ? ` (${dev.level_percent}%)` : ""}
                  </option>
                ))}
              {resourceType === "BLOOD" &&
                availableBlood.map((prod) => (
                  <option key={prod.id} value={prod.id}>
                    {prod.blood_group} · {BLOOD_COMPONENT_SHORT[prod.component]}{" "}
                    ({prod.quantity} u. dispo)
                    {prod.lot_number ? ` · Lot ${prod.lot_number}` : ""}
                  </option>
                ))}
            </select>
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Quantité *
            </label>
            <input
              type="number"
              min={1}
              max={isQuantityLocked ? 1 : Math.max(1, maxBloodQty)}
              value={isQuantityLocked ? 1 : quantity}
              disabled={isQuantityLocked}
              onChange={(e) => {
                const parsed = Number.parseInt(e.target.value, 10);
                setQuantity(Number.isNaN(parsed) ? 1 : parsed);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm tabular-nums text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:disabled:bg-slate-800/70 dark:disabled:text-slate-400"
            />
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              {isQuantityLocked
                ? "Verrouillée à 1 pour un lit ou un équipement O₂."
                : selectedBloodProduct
                  ? `Stock disponible sur ce lot : ${selectedBloodProduct.quantity} unité(s).`
                  : "Sélectionnez un lot sanguin pour borner la quantité."}
            </p>
          </div>

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Expiration de la réservation
            </label>
            <input
              type="datetime-local"
              value={expiresAtLocal}
              onChange={(e) => setExpiresAtLocal(e.target.value)}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-xs text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
            Réservé pour (Patient / Service / Référence) *
          </label>
          <input
            type="text"
            required
            maxLength={255}
            value={reservedFor}
            onChange={(e) => setReservedFor(e.target.value)}
            placeholder="ex. Transfert SAMU #482 — Bloc opératoire"
            className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
            Motif clinique (optionnel)
          </label>
          <textarea
            rows={2}
            maxLength={500}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Précisions pour l'équipe de garde…"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div className="flex items-center justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            Annuler
          </button>
          <button
            type="submit"
            disabled={isSubmitting}
            className="h-10 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white transition-colors hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
          >
            {isSubmitting ? "Enregistrement…" : "Confirmer la réservation"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

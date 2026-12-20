import { useState, type FormEvent } from "react";
import { Building2, Plus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { ApiError } from "../../services/api";

export function PlatformAdminOnboarding() {
  const { createOrganization, organizations, selectOrganization } = useAuth();
  const { pushToast } = useToast();

  const [name, setName] = useState("");
  const [city, setCity] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleCreateFirst = async (e: FormEvent) => {
    e.preventDefault();
    const trimmedName = name.trim();
    if (!trimmedName) {
      setError("Veuillez saisir le nom du premier établissement.");
      return;
    }

    setError(null);
    setIsSubmitting(true);
    try {
      const org = await createOrganization({
        name: trimmedName,
        city: city.trim() || null,
        active: true,
      });
      pushToast({
        tone: "success",
        title: `Établissement « ${org.name} » initialisé`,
        description: "Vous pouvez maintenant configurer les services et ressources.",
      });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Impossible de créer cet établissement."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl py-8">
      <div className="rounded-xl border border-slate-200 bg-white p-8 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-50 text-teal-700 dark:bg-teal-950/60 dark:text-teal-400">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
              {organizations.length === 0
                ? "Créez votre premier établissement"
                : "Sélectionnez un établissement actif"}
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              En tant qu&apos;administrateur plateforme, sélectionnez ou créez un
              établissement pour activer l&apos;en-tête multi-tenant et la
              supervision temps réel.
            </p>
          </div>
        </div>

        {organizations.length > 0 && (
          <div className="mt-6 space-y-2 border-t border-slate-200 pt-5 dark:border-slate-800">
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Établissements disponibles
            </p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {organizations.map((org) => (
                <button
                  key={org.id}
                  type="button"
                  onClick={() => selectOrganization(org.id)}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-3 text-left transition-colors hover:border-teal-600 hover:bg-slate-50 dark:border-slate-700 dark:hover:border-teal-500 dark:hover:bg-slate-800/60"
                >
                  <div>
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                      {org.name}
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {org.city || "Ville non renseignée"}
                    </p>
                  </div>
                  <span className="text-xs font-medium text-teal-700 dark:text-teal-400">
                    Ouvrir
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}

        <form
          onSubmit={handleCreateFirst}
          className="mt-6 space-y-4 border-t border-slate-200 pt-6 dark:border-slate-800"
        >
          <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Créer un nouvel établissement
          </p>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Nom de l&apos;établissement *
              </label>
              <input
                type="text"
                required
                maxLength={255}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="ex. Hôpital Universitaire Nord"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Ville
              </label>
              <input
                type="text"
                maxLength={128}
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="ex. Lyon"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white transition-colors hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              <Plus className="h-4 w-4" />
              {isSubmitting
                ? "Création en cours…"
                : "Créer et activer l'établissement"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

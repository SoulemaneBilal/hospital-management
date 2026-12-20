import { useState, type FormEvent } from "react";
import {
  Activity,
  ChevronDown,
  ChevronUp,
  Lock,
  Mail,
  Moon,
  RotateCcw,
  Server,
  Sun,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { API_BASE_URL, ApiError } from "../../services/api";

export function LoginView() {
  const { login, apiBaseUrl, updateApiBaseUrl } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showServerConfig, setShowServerConfig] = useState(false);
  const [serverUrlDraft, setServerUrlDraft] = useState(apiBaseUrl);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    const trimmedUrl = serverUrlDraft.trim();
    if (trimmedUrl && trimmedUrl !== apiBaseUrl) {
      updateApiBaseUrl(trimmedUrl);
    }

    setIsSubmitting(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Échec de l'authentification. Vérifiez vos identifiants."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResetServerUrl = () => {
    updateApiBaseUrl(null);
    setServerUrlDraft(API_BASE_URL);
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 dark:bg-slate-950">
      <header className="flex items-center justify-between gap-8 border-b border-slate-200 bg-white px-6 py-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-2.5 whitespace-nowrap shrink-0">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-white dark:bg-teal-600">
            <Activity className="h-4 w-4" />
          </span>
          <span className="font-[var(--font-display)] text-base font-bold tracking-tight text-slate-900 dark:text-slate-100">
            HMS Clinical Resource Manager
          </span>
        </div>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label="Basculer mode clair / garde de nuit"
          className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 whitespace-nowrap shrink-0 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          {theme === "dark" ? (
            <>
              <Sun className="h-4 w-4 text-amber-400" />
              <span>Mode jour</span>
            </>
          ) : (
            <>
              <Moon className="h-4 w-4 text-slate-600" />
              <span>Garde de nuit</span>
            </>
          )}
        </button>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 items-center justify-center px-6 py-12">
        <div className="grid w-full grid-cols-1 items-stretch gap-8 lg:grid-cols-12">
          {/* Colonne contexte clinique */}
          <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-8 lg:col-span-6 dark:border-slate-800 dark:bg-slate-900">
            <div>
              <p className="text-xs font-medium text-teal-700 dark:text-teal-400">
                Supervision hospitalière temps réel · FHIR R4 &amp; OpenHIM
              </p>
              <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
                Pilotage unifié des ressources critiques
              </h1>
              <p className="mt-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                Suivez instantanément la disponibilité des lits par service, les
                équipements d&apos;oxygénothérapie, les réserves de la banque de
                sang et les réservations temporaires de votre établissement.
              </p>
            </div>

            <div className="mt-8 space-y-4 border-t border-slate-200 pt-6 dark:border-slate-800">
              <div className="flex items-baseline justify-between gap-4">
                <span className="text-sm font-medium text-slate-900 dark:text-slate-100">
                  Synchronisation WebSocket
                </span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Mises à jour SIH internes et externes
                </span>
              </div>
              <div className="flex items-baseline justify-between gap-4">
                <span className="text-sm font-medium text-slate-900 dark:text-slate-100">
                  Isolation multi-établissement
                </span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Contrôle d&apos;accès par rôle RBAC
                </span>
              </div>
              <div className="flex items-baseline justify-between gap-4">
                <span className="text-sm font-medium text-slate-900 dark:text-slate-100">
                  Alertes de seuils critiques
                </span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Notifications in-app et acquittement tracé
                </span>
              </div>
            </div>
          </div>

          {/* Colonne formulaire d'authentification */}
          <div className="flex flex-col justify-center rounded-xl border border-slate-200 bg-white p-8 lg:col-span-6 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
              Connexion au poste clinique
            </h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Identifiez-vous avec votre compte hospitalier autorisé.
            </p>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {error && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
                >
                  {error}
                </div>
              )}

              <div>
                <label
                  htmlFor="login-email"
                  className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200"
                >
                  Adresse email professionnelle
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="login-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="nom.prenom@hopital.org"
                    className="h-11 w-full rounded-lg border border-slate-300 bg-white pr-3.5 pl-10 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="login-password"
                  className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200"
                >
                  Mot de passe
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="login-password"
                    type="password"
                    autoComplete="current-password"
                    required
                    maxLength={128}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••••••"
                    className="h-11 w-full rounded-lg border border-slate-300 bg-white pr-3.5 pl-10 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="mt-2 h-11 w-full rounded-lg bg-teal-700 px-4 text-sm font-semibold text-white transition-colors hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
              >
                {isSubmitting ? "Authentification en cours…" : "Se connecter"}
              </button>
            </form>

            {/* Surcharge optionnelle de l'URL FastAPI */}
            <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
              <button
                type="button"
                onClick={() => setShowServerConfig((v) => !v)}
                className="flex w-full items-center justify-between text-xs font-medium text-slate-500 transition-colors hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
              >
                <span className="inline-flex items-center gap-1.5">
                  <Server className="h-3.5 w-3.5" />
                  Serveur API :{" "}
                  <span className="font-mono text-slate-700 dark:text-slate-300">
                    {apiBaseUrl}
                  </span>
                </span>
                {showServerConfig ? (
                  <ChevronUp className="h-4 w-4" />
                ) : (
                  <ChevronDown className="h-4 w-4" />
                )}
              </button>

              {showServerConfig && (
                <div className="mt-3 space-y-2.5">
                  <label
                    htmlFor="api-base-url"
                    className="block text-xs text-slate-600 dark:text-slate-400"
                  >
                    Adresse du backend FastAPI (défaut VITE_API_URL :{" "}
                    <span className="font-mono">{API_BASE_URL}</span>)
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      id="api-base-url"
                      type="url"
                      value={serverUrlDraft}
                      onChange={(e) => setServerUrlDraft(e.target.value)}
                      onBlur={() => updateApiBaseUrl(serverUrlDraft)}
                      placeholder="http://localhost:8000"
                      className="h-9 flex-1 rounded-lg border border-slate-300 bg-white px-3 font-mono text-xs text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                    />
                    <button
                      type="button"
                      onClick={() => updateApiBaseUrl(serverUrlDraft)}
                      className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      Appliquer
                    </button>
                    <button
                      type="button"
                      onClick={handleResetServerUrl}
                      title="Réinitialiser sur VITE_API_URL"
                      className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

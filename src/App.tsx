import { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ClinicalDataProvider } from "./context/ClinicalDataContext";
import { LoginView } from "./components/auth/LoginView";
import { PlatformAdminOnboarding } from "./components/auth/PlatformAdminOnboarding";
import { AppShell, type AppRoute } from "./components/layout/AppShell";
import { DashboardView } from "./components/views/DashboardView";
import { BedsAndWardsView } from "./components/views/BedsAndWardsView";
import { OxygenView } from "./components/views/OxygenView";
import { BloodBankView } from "./components/views/BloodBankView";
import { ReservationsView } from "./components/views/ReservationsView";
import { AlertsAndRulesView } from "./components/views/AlertsAndRulesView";
import { AdminView } from "./components/views/AdminView";
import {
  ReservationModal,
  type ReservationDraft,
} from "./components/modals/ReservationModal";
import { ToastContainer } from "./components/ui/ToastContainer";

function AuthenticatedWorkspace() {
  const { user, activeOrgId, isInitializing, isPlatformAdmin, canAdminHospital } =
    useAuth();

  const [activeRoute, setActiveRoute] = useState<AppRoute>("dashboard");
  const [reservationDraft, setReservationDraft] =
    useState<ReservationDraft | null>(null);

  // Redirection de sécurité si l'utilisateur n'est pas admin et tente d'ouvrir Admin
  useEffect(() => {
    if (activeRoute === "admin" && !canAdminHospital) {
      setActiveRoute("dashboard");
    }
  }, [activeRoute, canAdminHospital]);

  // Synchronise /login dans l'URL sans briser le SPA
  useEffect(() => {
    if (isInitializing) return;
    const currentPath = window.location.pathname;
    if (!user && currentPath !== "/login") {
      window.history.replaceState(null, "", "/login");
    } else if (user && currentPath === "/login") {
      window.history.replaceState(null, "", "/");
    }
  }, [user, isInitializing]);

  if (isInitializing) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-slate-50 dark:bg-slate-950">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-700 text-white dark:bg-teal-600">
          <Activity className="h-5 w-5 animate-pulse" />
        </span>
        <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
          Vérification de la session clinique…
        </p>
      </div>
    );
  }

  if (!user) {
    return <LoginView />;
  }

  return (
    <AppShell activeRoute={activeRoute} onNavigate={setActiveRoute}>
      {!activeOrgId ? (
        isPlatformAdmin ? (
          <PlatformAdminOnboarding />
        ) : (
          <div className="mx-auto max-w-lg rounded-xl border border-rose-200 bg-white p-6 text-center dark:border-rose-900/60 dark:bg-slate-900">
            <h1 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Aucun établissement rattaché
            </h1>
            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
              Votre compte n&apos;est associé à aucun identifiant d&apos;établissement.
              Contactez un administrateur plateforme.
            </p>
          </div>
        )
      ) : (
        <>
          {activeRoute === "dashboard" && (
            <DashboardView onNavigate={setActiveRoute} />
          )}
          {activeRoute === "beds" && (
            <BedsAndWardsView onOpenReservation={setReservationDraft} />
          )}
          {activeRoute === "oxygen" && (
            <OxygenView onOpenReservation={setReservationDraft} />
          )}
          {activeRoute === "blood" && (
            <BloodBankView onOpenReservation={setReservationDraft} />
          )}
          {activeRoute === "reservations" && (
            <ReservationsView onOpenReservation={setReservationDraft} />
          )}
          {activeRoute === "alerts" && <AlertsAndRulesView />}
          {activeRoute === "admin" && canAdminHospital && <AdminView />}
        </>
      )}

      <ReservationModal
        open={reservationDraft !== null}
        initialDraft={reservationDraft}
        onClose={() => setReservationDraft(null)}
      />
    </AppShell>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <ClinicalDataProvider>
            <AuthenticatedWorkspace />
            <ToastContainer />
          </ClinicalDataProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;

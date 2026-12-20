import { useState, type ReactNode } from "react";
import {
  Activity,
  BedDouble,
  Bell,
  Building2,
  CalendarClock,
  Droplets,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Plus,
  ShieldCheck,
  Sun,
  Wind,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { useClinicalData } from "../../context/ClinicalDataContext";
import { ROLE_LABELS } from "../../utils/clinical";
import { OrganizationModal } from "../modals/OrganizationModal";
import { NotificationsDrawer } from "../notifications/NotificationsDrawer";

export type AppRoute =
  | "dashboard"
  | "beds"
  | "oxygen"
  | "blood"
  | "reservations"
  | "alerts"
  | "admin";

interface NavItem {
  id: AppRoute;
  label: string;
  icon: typeof LayoutDashboard;
  adminOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Tableau de bord", icon: LayoutDashboard },
  { id: "beds", label: "Lits & Services", icon: BedDouble },
  { id: "oxygen", label: "Oxygène", icon: Wind },
  { id: "blood", label: "Banque de Sang", icon: Droplets },
  { id: "reservations", label: "Réservations", icon: CalendarClock },
  { id: "alerts", label: "Alertes & Seuils", icon: Bell },
  { id: "admin", label: "Administration", icon: ShieldCheck, adminOnly: true },
];

interface AppShellProps {
  activeRoute: AppRoute;
  onNavigate: (route: AppRoute) => void;
  children: ReactNode;
}

export function AppShell({ activeRoute, onNavigate, children }: AppShellProps) {
  const {
    user,
    organizations,
    activeOrgId,
    activeOrganization,
    isPlatformAdmin,
    canAdminHospital,
    isReadOnly,
    selectOrganization,
    logout,
  } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { wsStatus, unreadCount } = useClinicalData();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [orgModalOpen, setOrgModalOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const visibleNavItems = NAV_ITEMS.filter(
    (item) => !item.adminOnly || canAdminHospital
  );

  const activeNavLabel =
    visibleNavItems.find((item) => item.id === activeRoute)?.label ??
    "Tableau de bord";

  const wsLabel =
    wsStatus === "connected"
      ? "En direct"
      : wsStatus === "reconnecting"
        ? "Reconnexion…"
        : "Hors ligne";

  const wsDotClass =
    wsStatus === "connected"
      ? "bg-emerald-500"
      : wsStatus === "reconnecting"
        ? "bg-amber-500"
        : "bg-slate-400";

  const handleSelectNav = (route: AppRoute) => {
    onNavigate(route);
    setSidebarOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white dark:bg-slate-900">
      {/* Brand */}
      <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5 dark:border-slate-800">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-teal-700 text-white dark:bg-teal-600">
            <Activity className="h-4 w-4" />
          </span>
          <span className="truncate font-[var(--font-display)] text-sm font-bold tracking-tight text-slate-900 dark:text-slate-100">
            HMS Clinical
          </span>
        </div>
        <button
          type="button"
          onClick={() => setSidebarOpen(false)}
          aria-label="Fermer le menu"
          className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 lg:hidden dark:text-slate-400 dark:hover:bg-slate-800"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {visibleNavItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeRoute === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelectNav(item.id)}
              className={`flex h-10 w-full items-center justify-between rounded-lg px-3 text-sm font-medium transition-colors whitespace-nowrap ${
                isActive
                  ? "bg-teal-50 text-teal-800 dark:bg-teal-950/60 dark:text-teal-300"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/80 dark:hover:text-slate-100"
              }`}
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive
                      ? "text-teal-700 dark:text-teal-400"
                      : "text-slate-400 dark:text-slate-500"
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </span>
              {item.id === "alerts" && unreadCount > 0 && (
                <span className="font-mono text-xs font-semibold tabular-nums text-rose-600 dark:text-rose-400">
                  {unreadCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Account Footer */}
      {user && (
        <div className="border-t border-slate-200 p-4 dark:border-slate-800">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
              {user.full_name}
            </p>
            <p className="truncate text-xs text-slate-500 dark:text-slate-400">
              {ROLE_LABELS[user.role]}
              {isReadOnly ? " · Lecture seule" : ""}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void logout()}
            className="mt-3 flex h-9 w-full items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 hover:text-rose-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-rose-400"
          >
            <LogOut className="h-3.5 w-3.5" />
            Déconnexion
          </button>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 lg:block dark:border-slate-800">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile / Tablet Sidebar Drawer */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          onClick={() => setSidebarOpen(false)}
        >
          <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-[2px]" />
          <div
            className="relative z-10 h-full w-64 border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
            onClick={(e) => e.stopPropagation()}
          >
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/95 px-4 backdrop-blur-sm sm:px-6 dark:border-slate-800 dark:bg-slate-900/95">
          {/* Left: Menu trigger + Breadcrumb */}
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Ouvrir la navigation"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 lg:hidden dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex min-w-0 items-center gap-2 text-sm">
              <span className="hidden text-slate-400 sm:inline dark:text-slate-500">
                {activeOrganization?.name ?? "HMS"}
              </span>
              <span className="hidden text-slate-300 sm:inline dark:text-slate-700">
                /
              </span>
              <span className="truncate font-semibold text-slate-900 dark:text-slate-100">
                {activeNavLabel}
              </span>
            </div>
          </div>

          {/* Right: Multi-tenant selector (PLATFORM_ADMIN), Live WS status, Notifications, Theme */}
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            {isPlatformAdmin ? (
              <div className="flex items-center gap-1.5">
                <div className="relative flex items-center">
                  <Building2 className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400" />
                  <select
                    aria-label="Établissement actif"
                    value={activeOrgId ?? ""}
                    onChange={(e) => {
                      if (e.target.value) selectOrganization(e.target.value);
                    }}
                    className="h-9 max-w-[160px] rounded-lg border border-slate-300 bg-white pr-7 pl-8 text-xs font-medium text-slate-800 focus:border-teal-600 focus:outline-none sm:max-w-[220px] dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  >
                    {organizations.length === 0 ? (
                      <option value="">Aucun établissement</option>
                    ) : (
                      organizations.map((org) => (
                        <option key={org.id} value={org.id}>
                          {org.name}
                          {org.city ? ` (${org.city})` : ""}
                        </option>
                      ))
                    )}
                  </select>
                </div>
                <button
                  type="button"
                  onClick={() => setOrgModalOpen(true)}
                  title="Créer un établissement"
                  className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 transition-colors hover:border-teal-600 hover:text-teal-700 whitespace-nowrap shrink-0 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:border-teal-500 dark:hover:text-teal-400"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span className="hidden xl:inline">Établissement</span>
                </button>
              </div>
            ) : (
              activeOrganization && (
                <span className="hidden items-center gap-1.5 text-xs text-slate-500 md:inline-flex dark:text-slate-400">
                  <Building2 className="h-3.5 w-3.5" />
                  <span className="max-w-[180px] truncate">
                    {activeOrganization.name}
                  </span>
                </span>
              )
            )}

            {/* État temps réel WebSocket */}
            {activeOrgId && (
              <div
                title={`WebSocket : ${wsLabel}`}
                className="hidden items-center gap-1.5 text-xs font-medium text-slate-600 sm:inline-flex whitespace-nowrap dark:text-slate-300"
              >
                <span
                  className={`h-2 w-2 rounded-full ${wsDotClass}`}
                  aria-hidden="true"
                />
                <span>{wsLabel}</span>
              </div>
            )}

            {/* Cloche Notifications */}
            {activeOrgId && (
              <button
                type="button"
                onClick={() => setDrawerOpen(true)}
                aria-label={`Notifications (${unreadCount} non lues)`}
                className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 font-mono text-[10px] font-semibold tabular-nums text-white">
                    {unreadCount > 99 ? "99+" : unreadCount}
                  </span>
                )}
              </button>
            )}

            {/* Bascule mode jour / garde de nuit */}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Basculer mode clair / garde de nuit"
              title={
                theme === "dark"
                  ? "Passer en mode jour clinique"
                  : "Passer en mode garde de nuit"
              }
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4 text-amber-400" />
              ) : (
                <Moon className="h-4 w-4 text-slate-600" />
              )}
            </button>
          </div>
        </header>

        {/* Main Viewport */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>

      <OrganizationModal
        open={orgModalOpen}
        onClose={() => setOrgModalOpen(false)}
      />

      <NotificationsDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onNavigateToRules={() => onNavigate("alerts")}
      />
    </div>
  );
}

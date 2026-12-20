import { useMemo } from "react";
import {
  AlertTriangle,
  ArrowRight,
  BedDouble,
  CalendarClock,
  Droplets,
  RefreshCw,
  Wind,
} from "lucide-react";
import { useClinicalData } from "../../context/ClinicalDataContext";
import type { AppRoute } from "../layout/AppShell";
import { ErrorBanner, SkeletonRows } from "../ui/StateViews";
import {
  BED_STATUS_BAR_STYLES,
  BED_STATUS_LABELS,
  BED_STATUS_ORDER,
  BED_STATUS_TEXT_STYLES,
  BLOOD_GROUP_ORDER,
  evaluateBloodExpiration,
  OXYGEN_STATUS_LABELS,
  OXYGEN_STATUS_ORDER,
  OXYGEN_STATUS_TEXT_STYLES,
  OXYGEN_TYPE_LABELS,
  OXYGEN_TYPE_ORDER,
} from "../../utils/clinical";

interface DashboardViewProps {
  onNavigate: (route: AppRoute) => void;
}

export function DashboardView({ onNavigate }: DashboardViewProps) {
  const {
    summary,
    summaryWardId,
    setSummaryWardId,
    wards,
    oxygen,
    blood,
    isLoadingCore,
    isLoadingSummary,
    loadError,
    refreshAll,
  } = useClinicalData();

  const lowOxygenDevices = useMemo(() => {
    const scoped = summaryWardId
      ? oxygen.filter((o) => o.ward_id === summaryWardId)
      : oxygen;
    return scoped
      .filter((o) => o.level_percent != null && o.level_percent <= 25)
      .sort((a, b) => (a.level_percent ?? 0) - (b.level_percent ?? 0));
  }, [oxygen, summaryWardId]);

  const expiringBloodCount = useMemo(() => {
    return blood.filter((item) => {
      if (item.status === "DISTRIBUTED") return false;
      const exp = evaluateBloodExpiration(item.expiration_date);
      return exp.state === "expiring_soon" || exp.state === "expired";
    }).length;
  }, [blood]);

  if (isLoadingCore && !summary) {
    return (
      <div className="space-y-6">
        <div className="h-10 w-64 animate-pulse rounded-lg bg-slate-200 dark:bg-slate-800" />
        <SkeletonRows rows={5} />
      </div>
    );
  }

  const freeBeds = summary?.beds.by_status["FREE"] ?? 0;
  const totalBeds = summary?.beds.total ?? 0;
  const occupiedBeds = summary?.beds.by_status["OCCUPIED"] ?? 0;
  const occupancyRate =
    totalBeds > 0 ? Math.round((occupiedBeds / totalBeds) * 100) : 0;

  const availableO2 = summary?.oxygen.by_status["AVAILABLE"] ?? 0;
  const totalO2 = summary?.oxygen.total ?? 0;

  const availableBlood = summary?.blood.available_units ?? 0;
  const totalBlood = summary?.blood.total_units ?? 0;

  return (
    <div className="space-y-6">
      {/* Page Header + Ward Filter */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Vue d&apos;ensemble clinique
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Disponibilité consolidée en temps réel des lits, équipements
            d&apos;oxygène et stocks sanguins.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-2">
            <label
              htmlFor="dashboard-ward-filter"
              className="text-xs font-medium text-slate-600 dark:text-slate-400"
            >
              Périmètre :
            </label>
            <select
              id="dashboard-ward-filter"
              value={summaryWardId ?? ""}
              onChange={(e) => setSummaryWardId(e.target.value || null)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            >
              <option value="">Tout l&apos;établissement</option>
              {wards.map((ward) => (
                <option key={ward.id} value={ward.id}>
                  {ward.name}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => void refreshAll()}
            disabled={isLoadingCore || isLoadingSummary}
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${
                isLoadingSummary ? "animate-spin" : ""
              }`}
            />
            Actualiser
          </button>
        </div>
      </div>

      {loadError && (
        <ErrorBanner message={loadError} onRetry={() => void refreshAll()} />
      )}

      {/* 4-column Top KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <button
          type="button"
          onClick={() => onNavigate("beds")}
          className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 text-left transition-colors hover:border-teal-600 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-teal-500"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Lits libres</span>
            <BedDouble className="h-4 w-4 text-slate-400 group-hover:text-teal-700 dark:group-hover:text-teal-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-mono text-3xl font-semibold tabular-nums text-emerald-700 dark:text-emerald-400">
              {freeBeds}
            </span>
            <span className="font-mono text-sm tabular-nums text-slate-500 dark:text-slate-400">
              / {totalBeds} lits
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-500 tabular-nums dark:text-slate-400">
            Taux d&apos;occupation : {occupancyRate}% · {occupiedBeds} occupé(s)
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("oxygen")}
          className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 text-left transition-colors hover:border-teal-600 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-teal-500"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Oxygène disponible</span>
            <Wind className="h-4 w-4 text-slate-400 group-hover:text-teal-700 dark:group-hover:text-teal-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-mono text-3xl font-semibold tabular-nums text-emerald-700 dark:text-emerald-400">
              {availableO2}
            </span>
            <span className="font-mono text-sm tabular-nums text-slate-500 dark:text-slate-400">
              / {totalO2} équipements
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-500 tabular-nums dark:text-slate-400">
            {summary?.oxygen.by_status["IN_USE"] ?? 0} utilisé(s) ·{" "}
            {summary?.oxygen.by_status["MAINTENANCE"] ?? 0} en maintenance
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("blood")}
          className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 text-left transition-colors hover:border-teal-600 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-teal-500"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Banque de sang (disponible)</span>
            <Droplets className="h-4 w-4 text-slate-400 group-hover:text-teal-700 dark:group-hover:text-teal-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-mono text-3xl font-semibold tabular-nums text-slate-900 dark:text-slate-100">
              {availableBlood}
            </span>
            <span className="font-mono text-sm tabular-nums text-slate-500 dark:text-slate-400">
              / {totalBlood} unités
            </span>
          </div>
          <p
            className={`mt-2 text-xs tabular-nums ${
              expiringBloodCount > 0
                ? "font-medium text-amber-700 dark:text-amber-400"
                : "text-slate-500 dark:text-slate-400"
            }`}
          >
            {expiringBloodCount > 0
              ? `${expiringBloodCount} lot(s) à péremption proche (≤ 7j) ou expiré(s)`
              : "Aucune alerte péremption à 7 jours"}
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("reservations")}
          className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 text-left transition-colors hover:border-teal-600 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-teal-500"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Réservations &amp; Alertes</span>
            <CalendarClock className="h-4 w-4 text-slate-400 group-hover:text-teal-700 dark:group-hover:text-teal-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-4">
            <span className="font-mono text-3xl font-semibold tabular-nums text-blue-700 dark:text-blue-400">
              {summary?.active_reservations ?? 0}
            </span>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              réservation(s) active(s)
            </span>
          </div>
          <p
            className={`mt-2 text-xs tabular-nums ${
              (summary?.unread_notifications ?? 0) > 0
                ? "font-medium text-rose-700 dark:text-rose-400"
                : "text-slate-500 dark:text-slate-400"
            }`}
          >
            {summary?.unread_notifications ?? 0} notification(s) non lue(s)
          </p>
        </button>
      </div>

      {/* Main 2-column Breakdown Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Beds Breakdown */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 lg:col-span-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Capacité litière par statut
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {summaryWardId
                  ? `Filtré sur : ${wards.find((w) => w.id === summaryWardId)?.name ?? "Service"}`
                  : "Tous les services confondus"}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("beds")}
              className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-800 whitespace-nowrap dark:text-teal-400 dark:hover:text-teal-300"
            >
              Gérer les lits
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Stacked Bar */}
          <div className="mt-5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            {totalBeds > 0 && (
              <div className="flex h-full w-full">
                {BED_STATUS_ORDER.map((status) => {
                  const count = summary?.beds.by_status[status] ?? 0;
                  if (count === 0) return null;
                  const pct = (count / totalBeds) * 100;
                  return (
                    <div
                      key={status}
                      style={{ width: `${pct}%` }}
                      className={`${BED_STATUS_BAR_STYLES[status]} h-full`}
                      title={`${BED_STATUS_LABELS[status]} : ${count}`}
                    />
                  );
                })}
              </div>
            )}
          </div>

          {/* Status Table */}
          <div className="mt-5 divide-y divide-slate-100 dark:divide-slate-800">
            {BED_STATUS_ORDER.map((status) => {
              const count = summary?.beds.by_status[status] ?? 0;
              const pct =
                totalBeds > 0 ? Math.round((count / totalBeds) * 100) : 0;
              return (
                <div
                  key={status}
                  className="flex items-center justify-between py-2.5 text-sm"
                >
                  <span
                    className={`font-medium ${BED_STATUS_TEXT_STYLES[status]}`}
                  >
                    {BED_STATUS_LABELS[status]}
                  </span>
                  <div className="flex items-center gap-4 font-mono tabular-nums">
                    <span className="text-xs text-slate-400 dark:text-slate-500">
                      {pct}%
                    </span>
                    <span className="w-10 text-right font-semibold text-slate-900 dark:text-slate-100">
                      {count}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Oxygen Breakdown */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 lg:col-span-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Parc d&apos;oxygénothérapie
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Répartition opérationnelle par statut et catégorie
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("oxygen")}
              className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-800 whitespace-nowrap dark:text-teal-400 dark:hover:text-teal-300"
            >
              Gérer l&apos;oxygène
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* By Type */}
          <div className="mt-5 grid grid-cols-3 gap-3 border-b border-slate-200 pb-5 dark:border-slate-800">
            {OXYGEN_TYPE_ORDER.map((type) => (
              <div key={type}>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {OXYGEN_TYPE_LABELS[type]}
                </p>
                <p className="mt-1 font-mono text-xl font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                  {summary?.oxygen.by_type[type] ?? 0}
                </p>
              </div>
            ))}
          </div>

          {/* By Status */}
          <div className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
            {OXYGEN_STATUS_ORDER.map((status) => {
              const count = summary?.oxygen.by_status[status] ?? 0;
              return (
                <div
                  key={status}
                  className="flex items-center justify-between py-2 text-sm"
                >
                  <span
                    className={`font-medium ${OXYGEN_STATUS_TEXT_STYLES[status]}`}
                  >
                    {OXYGEN_STATUS_LABELS[status]}
                  </span>
                  <span className="font-mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                    {count}
                  </span>
                </div>
              );
            })}
          </div>

          {lowOxygenDevices.length > 0 && (
            <div className="mt-4 border-t border-slate-200 pt-4 dark:border-slate-800">
              <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-700 dark:text-amber-400">
                <AlertTriangle className="h-3.5 w-3.5" />
                Niveaux bas détectés (≤ 25%)
              </p>
              <div className="mt-2 space-y-2">
                {lowOxygenDevices.slice(0, 3).map((dev) => (
                  <div
                    key={dev.id}
                    className="flex items-center justify-between gap-3 text-xs"
                  >
                    <span className="truncate text-slate-700 dark:text-slate-300">
                      {dev.name}
                      {dev.ward_name ? ` · ${dev.ward_name}` : ""}
                    </span>
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                        <div
                          className={`h-full ${
                            (dev.level_percent ?? 0) <= 10
                              ? "bg-rose-600"
                              : "bg-amber-500"
                          }`}
                          style={{ width: `${dev.level_percent ?? 0}%` }}
                        />
                      </div>
                      <span className="w-9 text-right font-mono font-semibold tabular-nums text-rose-700 dark:text-rose-400">
                        {dev.level_percent}%
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Blood Bank by ABO/Rh Group */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Stocks disponibles par groupe sanguin
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Unités au statut Disponible (tous composants confondus, échelle
              établissement)
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("blood")}
            className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-800 whitespace-nowrap dark:text-teal-400 dark:hover:text-teal-300"
          >
            Ouvrir la banque de sang
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
          {BLOOD_GROUP_ORDER.map((group) => {
            const units = summary?.blood.available_by_group[group] ?? 0;
            const isEmpty = units === 0;
            const isLow = units > 0 && units <= 2;
            return (
              <div
                key={group}
                className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50/70 px-4 py-3.5 dark:border-slate-800 dark:bg-slate-950/60"
              >
                <span className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                  {group}
                </span>
                <div className="mt-2 flex items-baseline justify-between">
                  <span
                    className={`font-mono text-2xl font-semibold tabular-nums ${
                      isEmpty
                        ? "text-rose-600 dark:text-rose-400"
                        : isLow
                          ? "text-amber-600 dark:text-amber-400"
                          : "text-emerald-700 dark:text-emerald-400"
                    }`}
                  >
                    {units}
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    {isEmpty ? "Rupture" : isLow ? "Faible" : "u."}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

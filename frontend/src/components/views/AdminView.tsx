import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Pencil,
  Plus,
  RefreshCw,
} from "lucide-react";
import { api, ApiError } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import type { AuditLogOut, Role, UserOut } from "../../types/api";
import { formatDateTime, ROLE_LABELS } from "../../utils/clinical";
import { Modal } from "../ui/Modal";
import { EmptyState, ErrorBanner, SkeletonRows } from "../ui/StateViews";

const PAGE_SIZE = 50;

export function AdminView() {
  const { user: currentUser, organizations, activeOrgId, isPlatformAdmin } =
    useAuth();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<"users" | "audit">("users");
  const [scopeToActiveOrg, setScopeToActiveOrg] = useState<boolean>(true);

  // Users state
  const [users, setUsers] = useState<UserOut[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [busyUserId, setBusyUserId] = useState<string | null>(null);

  // User Create / Edit Modal
  const [userModalOpen, setUserModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<UserOut | null>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("STAFF_MANAGER");
  const [orgFhirId, setOrgFhirId] = useState<string>("");
  const [isActive, setIsActive] = useState<boolean>(true);
  const [userFormError, setUserFormError] = useState<string | null>(null);
  const [isSavingUser, setIsSavingUser] = useState(false);

  // Audit state
  const [auditLogs, setAuditLogs] = useState<AuditLogOut[]>([]);
  const [loadingAudit, setLoadingAudit] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [auditOffset, setAuditOffset] = useState(0);
  const [expandedAuditId, setExpandedAuditId] = useState<string | null>(null);

  const orgNameById = useMemo(() => {
    const map = new Map<string, string>();
    for (const o of organizations) map.set(o.id, o.name);
    return map;
  }, [organizations]);

  const queryOrgId = isPlatformAdmin
    ? scopeToActiveOrg
      ? activeOrgId
      : null
    : undefined;

  const fetchUsers = useCallback(async () => {
    setLoadingUsers(true);
    setUsersError(null);
    try {
      const list = await api.listUsers(queryOrgId);
      setUsers(list);
    } catch (err) {
      setUsersError(
        err instanceof ApiError
          ? err.message
          : "Impossible de charger la liste des comptes."
      );
    } finally {
      setLoadingUsers(false);
    }
  }, [queryOrgId]);

  const fetchAuditLogs = useCallback(async () => {
    setLoadingAudit(true);
    setAuditError(null);
    try {
      const logs = await api.listAuditLogs({
        organization_fhir_id: queryOrgId,
        limit: PAGE_SIZE,
        offset: auditOffset,
      });
      setAuditLogs(logs);
    } catch (err) {
      setAuditError(
        err instanceof ApiError
          ? err.message
          : "Impossible de charger le journal d'audit."
      );
    } finally {
      setLoadingAudit(false);
    }
  }, [queryOrgId, auditOffset]);

  useEffect(() => {
    if (activeTab === "users") {
      void fetchUsers();
    } else {
      void fetchAuditLogs();
    }
  }, [activeTab, fetchUsers, fetchAuditLogs]);

  const assignableRoles: Role[] = isPlatformAdmin
    ? ["PLATFORM_ADMIN", "HOSPITAL_ADMIN", "STAFF_MANAGER", "EXTERNAL_READER"]
    : ["HOSPITAL_ADMIN", "STAFF_MANAGER", "EXTERNAL_READER"];

  const openCreateUser = () => {
    setEditingUser(null);
    setFullName("");
    setEmail("");
    setPassword("");
    setRole("STAFF_MANAGER");
    setOrgFhirId(activeOrgId ?? currentUser?.organization_fhir_id ?? "");
    setIsActive(true);
    setUserFormError(null);
    setUserModalOpen(true);
  };

  const openEditUser = (target: UserOut) => {
    setEditingUser(target);
    setFullName(target.full_name);
    setEmail(target.email);
    setPassword("");
    setRole(target.role);
    setOrgFhirId(target.organization_fhir_id ?? "");
    setIsActive(target.is_active);
    setUserFormError(null);
    setUserModalOpen(true);
  };

  const handleToggleUserActive = async (target: UserOut) => {
    setBusyUserId(target.id);
    try {
      const updated = await api.updateUser(target.id, {
        is_active: !target.is_active,
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      pushToast({
        tone: "info",
        title: updated.is_active
          ? `Compte de ${updated.full_name} activé`
          : `Compte de ${updated.full_name} désactivé`,
      });
    } catch (err) {
      pushToast({
        tone: "error",
        title: "Modification impossible",
        description: err instanceof ApiError ? err.message : undefined,
      });
    } finally {
      setBusyUserId(null);
    }
  };

  const handleSaveUser = async (e: FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) {
      setUserFormError("Le nom complet est obligatoire.");
      return;
    }
    if (!editingUser) {
      if (!email.trim()) {
        setUserFormError("L'adresse email est obligatoire.");
        return;
      }
      if (password.length < 8) {
        setUserFormError("Le mot de passe doit contenir au moins 8 caractères.");
        return;
      }
    } else if (password && password.length < 8) {
      setUserFormError(
        "Le nouveau mot de passe doit contenir au moins 8 caractères."
      );
      return;
    }

    const resolvedOrgId =
      role === "PLATFORM_ADMIN"
        ? null
        : isPlatformAdmin
          ? orgFhirId || null
          : currentUser?.organization_fhir_id ?? null;

    if (role !== "PLATFORM_ADMIN" && !resolvedOrgId) {
      setUserFormError("Un établissement est requis pour ce rôle.");
      return;
    }

    setUserFormError(null);
    setIsSavingUser(true);
    try {
      if (editingUser) {
        const updated = await api.updateUser(editingUser.id, {
          full_name: fullName.trim(),
          password: password ? password : null,
          role,
          organization_fhir_id: isPlatformAdmin ? resolvedOrgId : undefined,
          is_active: isActive,
        });
        setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
        pushToast({
          tone: "success",
          title: `Compte « ${updated.full_name} » mis à jour`,
        });
      } else {
        const created = await api.createUser({
          email: email.trim(),
          password,
          full_name: fullName.trim(),
          role,
          organization_fhir_id: resolvedOrgId,
        });
        setUsers((prev) => [created, ...prev]);
        pushToast({
          tone: "success",
          title: `Compte « ${created.full_name} » créé`,
        });
      }
      setUserModalOpen(false);
    } catch (err) {
      setUserFormError(
        err instanceof ApiError ? err.message : "Erreur lors de l'enregistrement."
      );
    } finally {
      setIsSavingUser(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Administration &amp; Traçabilité
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Gestion des comptes utilisateurs RBAC et consultation du journal
            d&apos;audit applicatif.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1 rounded-lg bg-slate-200/70 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setActiveTab("users")}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                activeTab === "users"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Comptes utilisateurs
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("audit")}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                activeTab === "audit"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Journal d&apos;audit
            </button>
          </div>

          {activeTab === "users" && (
            <button
              type="button"
              onClick={openCreateUser}
              className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white transition-colors hover:bg-teal-800 whitespace-nowrap dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              <Plus className="h-4 w-4" />
              Créer un compte
            </button>
          )}
        </div>
      </div>

      {/* Scope Bar for PLATFORM_ADMIN */}
      {isPlatformAdmin && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => {
                setScopeToActiveOrg(true);
                setAuditOffset(0);
              }}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                scopeToActiveOrg
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Établissement actif (
              {activeOrgId ? orgNameById.get(activeOrgId) ?? activeOrgId : "—"})
            </button>
            <button
              type="button"
              onClick={() => {
                setScopeToActiveOrg(false);
                setAuditOffset(0);
              }}
              className={`h-8 rounded-md px-3 text-xs font-medium transition-colors whitespace-nowrap ${
                !scopeToActiveOrg
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Tous les établissements
            </button>
          </div>

          <button
            type="button"
            onClick={() =>
              void (activeTab === "users" ? fetchUsers() : fetchAuditLogs())
            }
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Actualiser
          </button>
        </div>
      )}

      {activeTab === "users" ? (
        <>
          {usersError && (
            <ErrorBanner message={usersError} onRetry={() => void fetchUsers()} />
          )}
          {loadingUsers ? (
            <SkeletonRows rows={5} />
          ) : users.length === 0 ? (
            <EmptyState
              title="Aucun compte utilisateur"
              description="Créez des comptes pour le personnel soignant, les administrateurs ou les lecteurs externes."
              action={
                <button
                  type="button"
                  onClick={openCreateUser}
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
                >
                  <Plus className="h-4 w-4" />
                  Créer un premier compte
                </button>
              }
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <tr>
                    <th className="px-5 py-3">Utilisateur</th>
                    <th className="px-4 py-3">Rôle</th>
                    <th className="px-4 py-3">Établissement</th>
                    <th className="px-4 py-3">Statut</th>
                    <th className="px-4 py-3">Créé le</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {users.map((u) => (
                    <tr
                      key={u.id}
                      className="transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-3.5">
                        <p className="font-medium text-slate-900 dark:text-slate-100">
                          {u.full_name}
                        </p>
                        <p className="font-mono text-xs text-slate-500 dark:text-slate-400">
                          {u.email}
                        </p>
                      </td>
                      <td className="px-4 py-3.5 text-xs font-medium text-slate-700 dark:text-slate-300">
                        {ROLE_LABELS[u.role]}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-600 dark:text-slate-400">
                        {u.organization_fhir_id
                          ? orgNameById.get(u.organization_fhir_id) ??
                            u.organization_fhir_id
                          : "Plateforme globale"}
                      </td>
                      <td className="px-4 py-3.5">
                        <button
                          type="button"
                          disabled={
                            busyUserId === u.id || u.id === currentUser?.id
                          }
                          onClick={() => void handleToggleUserActive(u)}
                          className={`text-xs font-semibold underline-offset-2 hover:underline disabled:cursor-not-allowed disabled:no-underline ${
                            u.is_active
                              ? "text-emerald-700 dark:text-emerald-400"
                              : "text-rose-700 dark:text-rose-400"
                          }`}
                        >
                          {u.is_active ? "Actif" : "Désactivé"}
                        </button>
                      </td>
                      <td className="px-4 py-3.5 font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                        {formatDateTime(u.created_at)}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <button
                          type="button"
                          onClick={() => openEditUser(u)}
                          title="Modifier ce compte"
                          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      ) : (
        /* Journal d'Audit */
        <>
          {auditError && (
            <ErrorBanner
              message={auditError}
              onRetry={() => void fetchAuditLogs()}
            />
          )}
          {loadingAudit ? (
            <SkeletonRows rows={6} />
          ) : auditLogs.length === 0 ? (
            <EmptyState
              title="Aucune entrée dans le journal d'audit"
              description="Les actions métier (créations, transitions de statut, réservations, gestion des accès) apparaissent ici."
            />
          ) : (
            <div className="space-y-3">
              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                <table className="w-full min-w-[780px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                    <tr>
                      <th className="px-5 py-3">Horodatage</th>
                      <th className="px-4 py-3">Action</th>
                      <th className="px-4 py-3">Ressource</th>
                      <th className="px-4 py-3">Identifiant cible</th>
                      <th className="px-5 py-3 text-right">Détails</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {auditLogs.map((log) => {
                      const expanded = expandedAuditId === log.id;
                      const hasDetails = Object.keys(log.details || {}).length > 0;
                      return (
                        <tr
                          key={log.id}
                          className="align-top transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                        >
                          <td className="px-5 py-3 font-mono text-xs tabular-nums text-slate-500 whitespace-nowrap dark:text-slate-400">
                            {formatDateTime(log.created_at)}
                          </td>
                          <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900 dark:text-slate-100">
                            {log.action}
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-700 dark:text-slate-300">
                            {log.resource_type}
                          </td>
                          <td className="px-4 py-3 font-mono text-xs text-slate-500 dark:text-slate-400">
                            {log.resource_fhir_id || "—"}
                          </td>
                          <td className="px-5 py-3 text-right">
                            {hasDetails ? (
                              <div className="inline-block text-right">
                                <button
                                  type="button"
                                  onClick={() =>
                                    setExpandedAuditId(expanded ? null : log.id)
                                  }
                                  className="text-xs font-medium text-teal-700 hover:underline dark:text-teal-400"
                                >
                                  {expanded ? "Masquer" : "Voir JSON"}
                                </button>
                                {expanded && (
                                  <pre className="mt-2 max-w-md overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-left font-mono text-[11px] text-slate-700 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300">
                                    {JSON.stringify(log.details, null, 2)}
                                  </pre>
                                )}
                              </div>
                            ) : (
                              <span className="text-xs text-slate-400">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span className="font-mono tabular-nums">
                  Entrées {auditOffset + 1} – {auditOffset + auditLogs.length}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={auditOffset === 0}
                    onClick={() =>
                      setAuditOffset((prev) => Math.max(0, prev - PAGE_SIZE))
                    }
                    className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Précédent
                  </button>
                  <button
                    type="button"
                    disabled={auditLogs.length < PAGE_SIZE}
                    onClick={() => setAuditOffset((prev) => prev + PAGE_SIZE)}
                    className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Suivant
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {/* Modal User Create / Edit */}
      <Modal
        open={userModalOpen}
        onClose={() => setUserModalOpen(false)}
        title={
          editingUser
            ? `Modifier ${editingUser.full_name}`
            : "Nouveau compte utilisateur"
        }
      >
        <form onSubmit={handleSaveUser} className="space-y-4">
          {userFormError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
              {userFormError}
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              Nom complet *
            </label>
            <input
              type="text"
              required
              maxLength={255}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="ex. Dr Claire Moreau"
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          {!editingUser && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Adresse email *
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="claire.moreau@hopital.org"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
              {editingUser
                ? "Nouveau mot de passe (laisser vide pour conserver)"
                : "Mot de passe initial (8 caractères min.) *"}
            </label>
            <input
              type="password"
              required={!editingUser}
              minLength={editingUser ? undefined : 8}
              maxLength={128}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Rôle RBAC *
              </label>
              <select
                value={role}
                onChange={(e) => setRole(e.target.value as Role)}
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              >
                {assignableRoles.map((r) => (
                  <option key={r} value={r}>
                    {ROLE_LABELS[r]}
                  </option>
                ))}
              </select>
            </div>

            {isPlatformAdmin && role !== "PLATFORM_ADMIN" && (
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Établissement *
                </label>
                <select
                  required
                  value={orgFhirId}
                  onChange={(e) => setOrgFhirId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-teal-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                >
                  <option value="">Sélectionner…</option>
                  {organizations.map((org) => (
                    <option key={org.id} value={org.id}>
                      {org.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {editingUser && (
            <label className="flex cursor-pointer items-center gap-2.5 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-teal-700 focus:ring-teal-600 dark:border-slate-700"
              />
              <span>Compte actif</span>
            </label>
          )}

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setUserModalOpen(false)}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSavingUser}
              className="h-10 rounded-lg bg-teal-700 px-4 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              {isSavingUser ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

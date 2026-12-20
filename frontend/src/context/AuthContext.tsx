import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  api,
  clearStoredTokens,
  getStoredActiveOrgId,
  getStoredApiBaseUrl,
  getStoredTokens,
  registerApiAuthHooks,
  setApiTenantContext,
  setStoredApiBaseUrl,
  storeActiveOrgId,
  storeTokens,
} from "../services/api";
import type {
  OrganizationCreate,
  OrganizationOut,
  TokenPairResponse,
  UserOut,
} from "../types/api";

interface AuthContextValue {
  user: UserOut | null;
  accessToken: string | null;
  refreshToken: string | null;
  organizations: OrganizationOut[];
  activeOrgId: string | null;
  activeOrganization: OrganizationOut | null;
  isInitializing: boolean;
  isLoadingOrgs: boolean;
  apiBaseUrl: string;
  isPlatformAdmin: boolean;
  canAdminHospital: boolean;
  canOperate: boolean;
  isReadOnly: boolean;
  updateApiBaseUrl: (url: string | null) => void;
  login: (email: string, password: string) => Promise<void>;
  loginWithDemo: (email: string) => Promise<void>;
  logout: () => Promise<void>;
  selectOrganization: (orgId: string) => void;
  refreshOrganizations: () => Promise<OrganizationOut[]>;
  createOrganization: (payload: OrganizationCreate) => Promise<OrganizationOut>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(
    () => getStoredTokens().accessToken
  );
  const [refreshToken, setRefreshToken] = useState<string | null>(
    () => getStoredTokens().refreshToken
  );
  const [organizations, setOrganizations] = useState<OrganizationOut[]>([]);
  const [activeOrgId, setActiveOrgId] = useState<string | null>(null);
  const [isInitializing, setIsInitializing] = useState<boolean>(true);
  const [isLoadingOrgs, setIsLoadingOrgs] = useState<boolean>(false);
  const [apiBaseUrl, setApiBaseUrlState] = useState<string>(() =>
    getStoredApiBaseUrl()
  );

  const clearLocalSession = useCallback(() => {
    clearStoredTokens();
    setUser(null);
    setAccessToken(null);
    setRefreshToken(null);
    setOrganizations([]);
    setActiveOrgId(null);
    setApiTenantContext(null, null);
  }, []);

  const syncOrganizationsForUser = useCallback(async (profile: UserOut) => {
    setIsLoadingOrgs(true);
    try {
      const orgs = await api.listOrganizations();
      setOrganizations(orgs);

      if (profile.role === "PLATFORM_ADMIN") {
        const persisted = getStoredActiveOrgId();
        const validPersisted = persisted
          ? orgs.find((o) => o.id === persisted)?.id ?? null
          : null;
        const resolved = validPersisted ?? orgs[0]?.id ?? null;
        setActiveOrgId(resolved);
        storeActiveOrgId(resolved);
        setApiTenantContext(profile.role, resolved);
      } else {
        const tenantOrg = profile.organization_fhir_id;
        setActiveOrgId(tenantOrg);
        setApiTenantContext(profile.role, tenantOrg);
      }
      return orgs;
    } catch {
      if (profile.role !== "PLATFORM_ADMIN") {
        setActiveOrgId(profile.organization_fhir_id);
        setApiTenantContext(profile.role, profile.organization_fhir_id);
      }
      return [];
    } finally {
      setIsLoadingOrgs(false);
    }
  }, []);

  useEffect(() => {
    registerApiAuthHooks({
      onTokensRotated: (pair: TokenPairResponse) => {
        setAccessToken(pair.access_token);
        setRefreshToken(pair.refresh_token);
        setUser(pair.user);
      },
      onSessionExpired: () => {
        clearLocalSession();
      },
    });
    return () => {
      registerApiAuthHooks(null);
    };
  }, [clearLocalSession]);

  // Keep API client tenant context synced
  useEffect(() => {
    setApiTenantContext(user?.role ?? null, activeOrgId);
  }, [user?.role, activeOrgId]);

  // Restore session on mount via GET /api/v1/auth/me
  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      const tokens = getStoredTokens();
      if (!tokens.accessToken && !tokens.refreshToken) {
        if (!cancelled) setIsInitializing(false);
        return;
      }

      try {
        const profile = await api.me();
        if (cancelled) return;
        const latestTokens = getStoredTokens();
        setAccessToken(latestTokens.accessToken);
        setRefreshToken(latestTokens.refreshToken);
        setUser(profile);
        await syncOrganizationsForUser(profile);
      } catch {
        if (!cancelled) {
          clearLocalSession();
        }
      } finally {
        if (!cancelled) {
          setIsInitializing(false);
        }
      }
    }

    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [clearLocalSession, syncOrganizationsForUser]);

  const updateApiBaseUrl = useCallback((url: string | null) => {
    const resolved = setStoredApiBaseUrl(url);
    setApiBaseUrlState(resolved);
  }, []);

  const finalizeAuthSession = useCallback(
    async (pair: TokenPairResponse) => {
      storeTokens(pair.access_token, pair.refresh_token);
      setAccessToken(pair.access_token);
      setRefreshToken(pair.refresh_token);

      // Charger le profil officiel via GET /api/v1/auth/me
      const profile = await api.me();
      setUser(profile);
      await syncOrganizationsForUser(profile);
    },
    [syncOrganizationsForUser]
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const pair = await api.login({ email: email.trim(), password });
      await finalizeAuthSession(pair);
    },
    [finalizeAuthSession]
  );

  const loginWithDemo = useCallback(
    async (email: string) => {
      const pair = await api.demoLogin({ email: email.trim() });
      await finalizeAuthSession(pair);
    },
    [finalizeAuthSession]
  );

  const logout = useCallback(async () => {
    const { refreshToken: currentRefresh } = getStoredTokens();
    try {
      if (currentRefresh) {
        await api.logout({ refresh_token: currentRefresh });
      }
    } catch {
      // Déconnexion locale garantie même si le serveur ne répond plus
    } finally {
      clearLocalSession();
    }
  }, [clearLocalSession]);

  const selectOrganization = useCallback(
    (orgId: string) => {
      if (user?.role !== "PLATFORM_ADMIN") return;
      setActiveOrgId(orgId);
      storeActiveOrgId(orgId);
      setApiTenantContext(user.role, orgId);
    },
    [user?.role]
  );

  const refreshOrganizations = useCallback(async () => {
    if (!user) return [];
    return syncOrganizationsForUser(user);
  }, [syncOrganizationsForUser, user]);

  const createOrganization = useCallback(
    async (payload: OrganizationCreate) => {
      const created = await api.createOrganization(payload);
      setOrganizations((prev) => {
        const exists = prev.some((o) => o.id === created.id);
        return exists ? prev.map((o) => (o.id === created.id ? created : o)) : [...prev, created];
      });
      if (user?.role === "PLATFORM_ADMIN") {
        setActiveOrgId(created.id);
        storeActiveOrgId(created.id);
        setApiTenantContext(user.role, created.id);
      }
      return created;
    },
    [user?.role]
  );

  const isPlatformAdmin = user?.role === "PLATFORM_ADMIN";
  const canAdminHospital =
    user?.role === "PLATFORM_ADMIN" || user?.role === "HOSPITAL_ADMIN";
  const canOperate =
    user?.role === "PLATFORM_ADMIN" ||
    user?.role === "HOSPITAL_ADMIN" ||
    user?.role === "STAFF_MANAGER";
  const isReadOnly = user?.role === "EXTERNAL_READER";

  const activeOrganization = useMemo(() => {
    if (!activeOrgId) return null;
    return organizations.find((o) => o.id === activeOrgId) ?? null;
  }, [activeOrgId, organizations]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      refreshToken,
      organizations,
      activeOrgId,
      activeOrganization,
      isInitializing,
      isLoadingOrgs,
      apiBaseUrl,
      isPlatformAdmin,
      canAdminHospital,
      canOperate,
      isReadOnly,
      updateApiBaseUrl,
      login,
      loginWithDemo,
      logout,
      selectOrganization,
      refreshOrganizations,
      createOrganization,
    }),
    [
      user,
      accessToken,
      refreshToken,
      organizations,
      activeOrgId,
      activeOrganization,
      isInitializing,
      isLoadingOrgs,
      apiBaseUrl,
      isPlatformAdmin,
      canAdminHospital,
      canOperate,
      isReadOnly,
      updateApiBaseUrl,
      login,
      loginWithDemo,
      logout,
      selectOrganization,
      refreshOrganizations,
      createOrganization,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth doit être utilisé dans AuthProvider");
  }
  return ctx;
}

import type {
  AlertRuleCreate,
  AlertRuleOut,
  AlertRuleUpdate,
  AuditLogOut,
  BedCreate,
  BedOut,
  BedStatus,
  BedStatusUpdate,
  BedUpdate,
  BloodComponent,
  BloodGroup,
  BloodProductCreate,
  BloodProductOut,
  BloodProductStatus,
  BloodProductUpdate,
  BloodStatusUpdate,
  DashboardSummaryOut,
  DemoAccountOut,
  DemoLoginRequest,
  HTTPValidationError,
  LoginRequest,
  LogoutRequest,
  NotificationOut,
  OrganizationCreate,
  OrganizationOut,
  OrganizationUpdate,
  OxygenDeviceCreate,
  OxygenDeviceOut,
  OxygenDeviceStatus,
  OxygenDeviceType,
  OxygenDeviceUpdate,
  OxygenStatusUpdate,
  RefreshRequest,
  ReservableResourceType,
  ReservationCreate,
  ReservationOut,
  ReservationStatus,
  Role,
  TokenPairResponse,
  UserCreate,
  UserOut,
  UserUpdate,
  WardCreate,
  WardOut,
  WardUpdate,
} from "../types/api";

export const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

const STORAGE_KEYS = {
  accessToken: "hms_access_token",
  refreshToken: "hms_refresh_token",
  activeOrgId: "hms_active_org_id",
  apiBaseUrlOverride: "hms_api_base_url",
} as const;

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

interface AuthSessionHooks {
  onTokensRotated: (tokens: TokenPairResponse) => void;
  onSessionExpired: () => void;
}

let sessionHooks: AuthSessionHooks | null = null;
let currentRole: Role | null = null;
let currentActiveOrgId: string | null = null;
let refreshMutex: Promise<TokenPairResponse> | null = null;

export function registerApiAuthHooks(hooks: AuthSessionHooks | null): void {
  sessionHooks = hooks;
}

export function setApiTenantContext(role: Role | null, activeOrgId: string | null): void {
  currentRole = role;
  currentActiveOrgId = activeOrgId;
}

export function getStoredApiBaseUrl(): string {
  try {
    const override = localStorage.getItem(STORAGE_KEYS.apiBaseUrlOverride);
    if (override && override.trim()) {
      return override.trim().replace(/\/+$/, "");
    }
  } catch {
    // Ignore storage errors
  }
  return API_BASE_URL;
}

export function setStoredApiBaseUrl(url: string | null): string {
  try {
    if (url && url.trim()) {
      const normalized = url.trim().replace(/\/+$/, "");
      localStorage.setItem(STORAGE_KEYS.apiBaseUrlOverride, normalized);
      return normalized;
    }
    localStorage.removeItem(STORAGE_KEYS.apiBaseUrlOverride);
  } catch {
    // Ignore storage errors
  }
  return API_BASE_URL;
}

export function getWsBaseUrl(): string {
  return getStoredApiBaseUrl().replace(/^http/, "ws");
}

export function getStoredTokens(): {
  accessToken: string | null;
  refreshToken: string | null;
} {
  try {
    return {
      accessToken: localStorage.getItem(STORAGE_KEYS.accessToken),
      refreshToken: localStorage.getItem(STORAGE_KEYS.refreshToken),
    };
  } catch {
    return { accessToken: null, refreshToken: null };
  }
}

export function storeTokens(accessToken: string, refreshToken: string): void {
  try {
    localStorage.setItem(STORAGE_KEYS.accessToken, accessToken);
    localStorage.setItem(STORAGE_KEYS.refreshToken, refreshToken);
  } catch {
    // Ignore storage errors
  }
}

export function clearStoredTokens(): void {
  try {
    localStorage.removeItem(STORAGE_KEYS.accessToken);
    localStorage.removeItem(STORAGE_KEYS.refreshToken);
  } catch {
    // Ignore storage errors
  }
}

export function getStoredActiveOrgId(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEYS.activeOrgId);
  } catch {
    return null;
  }
}

export function storeActiveOrgId(orgId: string | null): void {
  try {
    if (orgId) {
      localStorage.setItem(STORAGE_KEYS.activeOrgId, orgId);
    } else {
      localStorage.removeItem(STORAGE_KEYS.activeOrgId);
    }
  } catch {
    // Ignore storage errors
  }
}

function parseFastApiError(body: unknown, fallbackStatus: number): string {
  if (body && typeof body === "object") {
    const payload = body as HTTPValidationError;
    if (typeof payload.detail === "string" && payload.detail.trim()) {
      return payload.detail;
    }
    if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      return payload.detail
        .map((item) => {
          const field = item.loc?.filter((part) => part !== "body").join(".");
          return field ? `${field} : ${item.msg}` : item.msg;
        })
        .join(" — ");
    }
  }
  if (fallbackStatus === 401) return "Session expirée ou authentification requise.";
  if (fallbackStatus === 403) return "Permissions insuffisantes pour cette action.";
  if (fallbackStatus === 404) return "Ressource introuvable.";
  if (fallbackStatus === 409) return "Conflit détecté sur cette ressource.";
  if (fallbackStatus >= 500) return "Erreur interne du serveur FastAPI / FHIR.";
  return `Erreur API (HTTP ${fallbackStatus}).`;
}

/**
 * Verrou anti-concurrence pour la rotation stricte des refresh tokens.
 * Partagé entre l'intercepteur HTTP 401 et la reconnexion WebSocket sur code 1008.
 */
export async function refreshSessionTokens(): Promise<TokenPairResponse> {
  if (refreshMutex) {
    return refreshMutex;
  }

  refreshMutex = (async () => {
    const { refreshToken } = getStoredTokens();
    if (!refreshToken) {
      clearStoredTokens();
      sessionHooks?.onSessionExpired();
      throw new ApiError("Aucun jeton de rafraîchissement disponible.", 401);
    }

    const baseUrl = getStoredApiBaseUrl();
    const body: RefreshRequest = { refresh_token: refreshToken };

    let response: Response;
    try {
      response = await fetch(`${baseUrl}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    } catch {
      throw new ApiError(
        `Impossible de joindre le serveur FastAPI (${baseUrl}).`,
        0
      );
    }

    if (!response.ok) {
      let errBody: unknown = null;
      try {
        errBody = await response.json();
      } catch {
        // Ignore parse errors
      }
      clearStoredTokens();
      sessionHooks?.onSessionExpired();
      throw new ApiError(
        parseFastApiError(errBody, response.status),
        response.status,
        errBody
      );
    }

    const pair = (await response.json()) as TokenPairResponse;
    // Rotation stricte : remplacer immédiatement access_token ET refresh_token
    storeTokens(pair.access_token, pair.refresh_token);
    sessionHooks?.onTokensRotated(pair);
    return pair;
  })();

  try {
    return await refreshMutex;
  } finally {
    refreshMutex = null;
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | null | undefined>;
  auth?: boolean;
  tenantScoped?: boolean;
  organizationIdOverride?: string | null;
  retryOnUnauthorized?: boolean;
}

function buildUrl(
  path: string,
  query?: Record<string, string | number | boolean | null | undefined>
): string {
  const baseUrl = getStoredApiBaseUrl();
  const url = new URL(`${baseUrl}${path}`);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = "GET",
    body,
    query,
    auth = true,
    tenantScoped = false,
    organizationIdOverride,
    retryOnUnauthorized = true,
  } = options;

  const headers: Record<string, string> = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (auth) {
    const { accessToken } = getStoredTokens();
    if (accessToken) {
      headers.Authorization = `Bearer ${accessToken}`;
    }
  }

  // Règle multi-tenant stricte : X-Organization-Id injecté uniquement pour PLATFORM_ADMIN
  if (tenantScoped && currentRole === "PLATFORM_ADMIN") {
    const orgHeader = organizationIdOverride ?? currentActiveOrgId;
    if (orgHeader) {
      headers["X-Organization-Id"] = orgHeader;
    }
  }

  const url = buildUrl(path, query);
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      `Connexion impossible au serveur FastAPI (${getStoredApiBaseUrl()}). Vérifiez que l'API est démarrée et le CORS configuré.`,
      0
    );
  }

  const isAuthBypassPath =
    path === "/api/v1/auth/login" || path === "/api/v1/auth/refresh";

  if (
    response.status === 401 &&
    auth &&
    retryOnUnauthorized &&
    !isAuthBypassPath
  ) {
    try {
      await refreshSessionTokens();
    } catch (refreshError) {
      throw refreshError;
    }
    return request<T>(path, { ...options, retryOnUnauthorized: false });
  }

  if (response.status === 204) {
    return undefined as T;
  }

  let parsedBody: unknown = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      parsedBody = await response.json();
    } catch {
      parsedBody = null;
    }
  }

  if (!response.ok) {
    throw new ApiError(
      parseFastApiError(parsedBody, response.status),
      response.status,
      parsedBody
    );
  }

  return parsedBody as T;
}

export const api = {
  // --- Auth ---
  login(payload: LoginRequest): Promise<TokenPairResponse> {
    return request<TokenPairResponse>("/api/v1/auth/login", {
      method: "POST",
      body: payload,
      auth: false,
      retryOnUnauthorized: false,
    });
  },

  listDemoAccounts(): Promise<DemoAccountOut[]> {
    return request<DemoAccountOut[]>("/api/v1/auth/demo-accounts", {
      method: "GET",
      auth: false,
      retryOnUnauthorized: false,
    });
  },

  demoLogin(payload: DemoLoginRequest): Promise<TokenPairResponse> {
    return request<TokenPairResponse>("/api/v1/auth/demo-login", {
      method: "POST",
      body: payload,
      auth: false,
      retryOnUnauthorized: false,
    });
  },

  refresh(payload: RefreshRequest): Promise<TokenPairResponse> {
    return request<TokenPairResponse>("/api/v1/auth/refresh", {
      method: "POST",
      body: payload,
      auth: false,
      retryOnUnauthorized: false,
    });
  },

  logout(payload: LogoutRequest): Promise<void> {
    return request<void>("/api/v1/auth/logout", {
      method: "POST",
      body: payload,
      auth: false,
      retryOnUnauthorized: false,
    });
  },

  me(): Promise<UserOut> {
    return request<UserOut>("/api/v1/auth/me", { method: "GET" });
  },

  // --- Organizations ---
  listOrganizations(): Promise<OrganizationOut[]> {
    return request<OrganizationOut[]>("/api/v1/organizations", { method: "GET" });
  },

  getOrganization(orgId: string): Promise<OrganizationOut> {
    return request<OrganizationOut>(
      `/api/v1/organizations/${encodeURIComponent(orgId)}`,
      { method: "GET" }
    );
  },

  createOrganization(payload: OrganizationCreate): Promise<OrganizationOut> {
    return request<OrganizationOut>("/api/v1/organizations", {
      method: "POST",
      body: payload,
    });
  },

  updateOrganization(
    orgId: string,
    payload: OrganizationUpdate
  ): Promise<OrganizationOut> {
    return request<OrganizationOut>(
      `/api/v1/organizations/${encodeURIComponent(orgId)}`,
      { method: "PATCH", body: payload }
    );
  },

  // --- Dashboard ---
  getDashboardSummary(wardId?: string | null): Promise<DashboardSummaryOut> {
    return request<DashboardSummaryOut>("/api/v1/dashboard/summary", {
      method: "GET",
      tenantScoped: true,
      query: { ward_id: wardId },
    });
  },

  // --- Wards ---
  listWards(): Promise<WardOut[]> {
    return request<WardOut[]>("/api/v1/wards", {
      method: "GET",
      tenantScoped: true,
    });
  },

  getWard(wardId: string): Promise<WardOut> {
    return request<WardOut>(`/api/v1/wards/${encodeURIComponent(wardId)}`, {
      method: "GET",
      tenantScoped: true,
    });
  },

  createWard(payload: WardCreate): Promise<WardOut> {
    return request<WardOut>("/api/v1/wards", {
      method: "POST",
      body: payload,
      tenantScoped: true,
    });
  },

  updateWard(wardId: string, payload: WardUpdate): Promise<WardOut> {
    return request<WardOut>(`/api/v1/wards/${encodeURIComponent(wardId)}`, {
      method: "PATCH",
      body: payload,
      tenantScoped: true,
    });
  },

  deleteWard(wardId: string): Promise<void> {
    return request<void>(`/api/v1/wards/${encodeURIComponent(wardId)}`, {
      method: "DELETE",
      tenantScoped: true,
    });
  },

  // --- Beds ---
  listBeds(params?: {
    ward_id?: string | null;
    status?: BedStatus | null;
  }): Promise<BedOut[]> {
    return request<BedOut[]>("/api/v1/beds", {
      method: "GET",
      tenantScoped: true,
      query: params,
    });
  },

  getBed(bedId: string): Promise<BedOut> {
    return request<BedOut>(`/api/v1/beds/${encodeURIComponent(bedId)}`, {
      method: "GET",
      tenantScoped: true,
    });
  },

  createBed(payload: BedCreate): Promise<BedOut> {
    return request<BedOut>("/api/v1/beds", {
      method: "POST",
      body: payload,
      tenantScoped: true,
    });
  },

  updateBed(bedId: string, payload: BedUpdate): Promise<BedOut> {
    return request<BedOut>(`/api/v1/beds/${encodeURIComponent(bedId)}`, {
      method: "PATCH",
      body: payload,
      tenantScoped: true,
    });
  },

  deleteBed(bedId: string): Promise<void> {
    return request<void>(`/api/v1/beds/${encodeURIComponent(bedId)}`, {
      method: "DELETE",
      tenantScoped: true,
    });
  },

  updateBedStatus(bedId: string, payload: BedStatusUpdate): Promise<BedOut> {
    return request<BedOut>(`/api/v1/beds/${encodeURIComponent(bedId)}/status`, {
      method: "PATCH",
      body: payload,
      tenantScoped: true,
    });
  },

  // --- Oxygen ---
  listOxygen(params?: {
    ward_id?: string | null;
    device_type?: OxygenDeviceType | null;
    status?: OxygenDeviceStatus | null;
  }): Promise<OxygenDeviceOut[]> {
    return request<OxygenDeviceOut[]>("/api/v1/oxygen", {
      method: "GET",
      tenantScoped: true,
      query: params,
    });
  },

  getOxygen(deviceId: string): Promise<OxygenDeviceOut> {
    return request<OxygenDeviceOut>(
      `/api/v1/oxygen/${encodeURIComponent(deviceId)}`,
      { method: "GET", tenantScoped: true }
    );
  },

  createOxygen(payload: OxygenDeviceCreate): Promise<OxygenDeviceOut> {
    return request<OxygenDeviceOut>("/api/v1/oxygen", {
      method: "POST",
      body: payload,
      tenantScoped: true,
    });
  },

  updateOxygen(
    deviceId: string,
    payload: OxygenDeviceUpdate
  ): Promise<OxygenDeviceOut> {
    return request<OxygenDeviceOut>(
      `/api/v1/oxygen/${encodeURIComponent(deviceId)}`,
      { method: "PATCH", body: payload, tenantScoped: true }
    );
  },

  deleteOxygen(deviceId: string): Promise<void> {
    return request<void>(`/api/v1/oxygen/${encodeURIComponent(deviceId)}`, {
      method: "DELETE",
      tenantScoped: true,
    });
  },

  updateOxygenStatus(
    deviceId: string,
    payload: OxygenStatusUpdate
  ): Promise<OxygenDeviceOut> {
    return request<OxygenDeviceOut>(
      `/api/v1/oxygen/${encodeURIComponent(deviceId)}/status`,
      { method: "PATCH", body: payload, tenantScoped: true }
    );
  },

  // --- Blood ---
  listBlood(params?: {
    blood_group?: BloodGroup | null;
    component?: BloodComponent | null;
    status?: BloodProductStatus | null;
  }): Promise<BloodProductOut[]> {
    return request<BloodProductOut[]>("/api/v1/blood", {
      method: "GET",
      tenantScoped: true,
      query: params,
    });
  },

  getBlood(productId: string): Promise<BloodProductOut> {
    return request<BloodProductOut>(
      `/api/v1/blood/${encodeURIComponent(productId)}`,
      { method: "GET", tenantScoped: true }
    );
  },

  createBlood(payload: BloodProductCreate): Promise<BloodProductOut> {
    return request<BloodProductOut>("/api/v1/blood", {
      method: "POST",
      body: payload,
      tenantScoped: true,
    });
  },

  updateBlood(
    productId: string,
    payload: BloodProductUpdate
  ): Promise<BloodProductOut> {
    return request<BloodProductOut>(
      `/api/v1/blood/${encodeURIComponent(productId)}`,
      { method: "PATCH", body: payload, tenantScoped: true }
    );
  },

  deleteBlood(productId: string): Promise<void> {
    return request<void>(`/api/v1/blood/${encodeURIComponent(productId)}`, {
      method: "DELETE",
      tenantScoped: true,
    });
  },

  updateBloodStatus(
    productId: string,
    payload: BloodStatusUpdate
  ): Promise<BloodProductOut> {
    return request<BloodProductOut>(
      `/api/v1/blood/${encodeURIComponent(productId)}/status`,
      { method: "PATCH", body: payload, tenantScoped: true }
    );
  },

  // --- Reservations ---
  listReservations(params?: {
    status?: ReservationStatus | null;
    resource_type?: ReservableResourceType | null;
  }): Promise<ReservationOut[]> {
    return request<ReservationOut[]>("/api/v1/reservations", {
      method: "GET",
      tenantScoped: true,
      query: params,
    });
  },

  getReservation(reservationId: string): Promise<ReservationOut> {
    return request<ReservationOut>(
      `/api/v1/reservations/${encodeURIComponent(reservationId)}`,
      { method: "GET", tenantScoped: true }
    );
  },

  createReservation(payload: ReservationCreate): Promise<ReservationOut> {
    return request<ReservationOut>("/api/v1/reservations", {
      method: "POST",
      body: payload,
      tenantScoped: true,
    });
  },

  fulfillReservation(reservationId: string): Promise<ReservationOut> {
    return request<ReservationOut>(
      `/api/v1/reservations/${encodeURIComponent(reservationId)}/fulfill`,
      { method: "POST", tenantScoped: true }
    );
  },

  cancelReservation(reservationId: string): Promise<ReservationOut> {
    return request<ReservationOut>(
      `/api/v1/reservations/${encodeURIComponent(reservationId)}/cancel`,
      { method: "POST", tenantScoped: true }
    );
  },

  // --- Alert Rules ---
  listAlertRules(): Promise<AlertRuleOut[]> {
    return request<AlertRuleOut[]>("/api/v1/alert-rules", {
      method: "GET",
      tenantScoped: true,
    });
  },

  createAlertRule(payload: AlertRuleCreate): Promise<AlertRuleOut> {
    return request<AlertRuleOut>("/api/v1/alert-rules", {
      method: "POST",
      body: payload,
      tenantScoped: true,
    });
  },

  updateAlertRule(
    ruleId: string,
    payload: AlertRuleUpdate
  ): Promise<AlertRuleOut> {
    return request<AlertRuleOut>(
      `/api/v1/alert-rules/${encodeURIComponent(ruleId)}`,
      { method: "PATCH", body: payload, tenantScoped: true }
    );
  },

  deleteAlertRule(ruleId: string): Promise<void> {
    return request<void>(`/api/v1/alert-rules/${encodeURIComponent(ruleId)}`, {
      method: "DELETE",
      tenantScoped: true,
    });
  },

  // --- Notifications ---
  listNotifications(params?: {
    unread_only?: boolean;
    limit?: number;
  }): Promise<NotificationOut[]> {
    return request<NotificationOut[]>("/api/v1/notifications", {
      method: "GET",
      tenantScoped: true,
      query: params,
    });
  },

  markNotificationRead(notificationId: string): Promise<NotificationOut> {
    return request<NotificationOut>(
      `/api/v1/notifications/${encodeURIComponent(notificationId)}/read`,
      { method: "PATCH", tenantScoped: true }
    );
  },

  markAllNotificationsRead(): Promise<Record<string, number>> {
    return request<Record<string, number>>("/api/v1/notifications/read-all", {
      method: "POST",
      tenantScoped: true,
    });
  },

  // --- Users (Admin) ---
  listUsers(organizationFhirId?: string | null): Promise<UserOut[]> {
    return request<UserOut[]>("/api/v1/users", {
      method: "GET",
      query: { organization_fhir_id: organizationFhirId },
    });
  },

  createUser(payload: UserCreate): Promise<UserOut> {
    return request<UserOut>("/api/v1/users", {
      method: "POST",
      body: payload,
    });
  },

  updateUser(userId: string, payload: UserUpdate): Promise<UserOut> {
    return request<UserOut>(`/api/v1/users/${encodeURIComponent(userId)}`, {
      method: "PATCH",
      body: payload,
    });
  },

  // --- Audit Logs (Admin) ---
  listAuditLogs(params?: {
    organization_fhir_id?: string | null;
    limit?: number;
    offset?: number;
  }): Promise<AuditLogOut[]> {
    return request<AuditLogOut[]>("/api/v1/audit-logs", {
      method: "GET",
      query: params,
    });
  },
};

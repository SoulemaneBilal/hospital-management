// Contrats DTO strictement alignés sur docs/openapi.json et docs/websocket-events.md

export type Role =
  | "PLATFORM_ADMIN"
  | "HOSPITAL_ADMIN"
  | "STAFF_MANAGER"
  | "EXTERNAL_READER";

export type BedStatus =
  | "FREE"
  | "OCCUPIED"
  | "CLEANING"
  | "CLOSED"
  | "RESERVED";

export type OxygenDeviceType = "CONCENTRATOR" | "CYLINDER" | "VENTILATOR";

export type OxygenDeviceStatus =
  | "AVAILABLE"
  | "IN_USE"
  | "RESERVED"
  | "MAINTENANCE"
  | "OUT_OF_SERVICE";

export type BloodGroup =
  | "O-"
  | "O+"
  | "A-"
  | "A+"
  | "B-"
  | "B+"
  | "AB-"
  | "AB+";

export type BloodComponent =
  | "WHOLE_BLOOD"
  | "PACKED_RED_CELLS"
  | "PLASMA"
  | "PLATELETS";

export type BloodProductStatus =
  | "AVAILABLE"
  | "RESERVED"
  | "DISTRIBUTED"
  | "EXPIRED";

export type ReservableResourceType = "BED" | "OXYGEN" | "BLOOD";

export type ReservationStatus = "ACTIVE" | "FULFILLED" | "CANCELLED";

export type AlertResourceType = "BED" | "OXYGEN" | "BLOOD";

export type NotificationSeverity = "WARNING" | "CRITICAL";

// --- Auth ---

export interface LoginRequest {
  email: string;
  password: string;
}

export interface DemoLoginRequest {
  email: string;
}

export interface DemoAccountOut {
  email: string;
  full_name: string;
  role: Role;
  organization_fhir_id?: string | null;
  organization_label: string;
  description: string;
}

export interface RefreshRequest {
  refresh_token: string;
}

export interface LogoutRequest {
  refresh_token: string;
}

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  organization_fhir_id: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type?: string;
  user: UserOut;
}

export interface UserCreate {
  email: string;
  password: string;
  full_name: string;
  role: Role;
  organization_fhir_id?: string | null;
}

export interface UserUpdate {
  full_name?: string | null;
  password?: string | null;
  role?: Role | null;
  organization_fhir_id?: string | null;
  is_active?: boolean | null;
}

// --- Organizations ---

export interface OrganizationOut {
  id: string;
  name: string;
  active: boolean;
  city?: string | null;
}

export interface OrganizationCreate {
  name: string;
  city?: string | null;
  active?: boolean;
}

export interface OrganizationUpdate {
  name?: string | null;
  city?: string | null;
  active?: boolean | null;
}

// --- Wards ---

export interface WardOut {
  id: string;
  organization_fhir_id: string;
  name: string;
  description?: string | null;
}

export interface WardCreate {
  name: string;
  description?: string | null;
}

export interface WardUpdate {
  name?: string | null;
  description?: string | null;
}

// --- Beds ---

export interface BedOut {
  id: string;
  organization_fhir_id: string;
  name: string;
  ward_id?: string | null;
  ward_name?: string | null;
  room_number?: string | null;
  status: BedStatus;
}

export interface BedCreate {
  name: string;
  ward_id: string;
  room_number?: string | null;
  status?: BedStatus;
}

export interface BedUpdate {
  name?: string | null;
  ward_id?: string | null;
  room_number?: string | null;
}

export interface BedStatusUpdate {
  status: BedStatus;
}

// --- Oxygen ---

export interface OxygenDeviceOut {
  id: string;
  organization_fhir_id: string;
  name: string;
  device_type: OxygenDeviceType;
  serial_number?: string | null;
  ward_id?: string | null;
  ward_name?: string | null;
  status: OxygenDeviceStatus;
  level_percent?: number | null;
}

export interface OxygenDeviceCreate {
  name: string;
  device_type: OxygenDeviceType;
  serial_number?: string | null;
  ward_id?: string | null;
  status?: OxygenDeviceStatus;
  level_percent?: number | null;
}

export interface OxygenDeviceUpdate {
  name?: string | null;
  device_type?: OxygenDeviceType | null;
  serial_number?: string | null;
  ward_id?: string | null;
  level_percent?: number | null;
}

export interface OxygenStatusUpdate {
  status: OxygenDeviceStatus;
  level_percent?: number | null;
}

// --- Blood ---

export interface BloodProductOut {
  id: string;
  organization_fhir_id: string;
  blood_group: BloodGroup;
  component: BloodComponent;
  status: BloodProductStatus;
  quantity: number;
  lot_number?: string | null;
  expiration_date?: string | null;
}

export interface BloodProductCreate {
  blood_group: BloodGroup;
  component?: BloodComponent;
  quantity?: number;
  lot_number?: string | null;
  status?: BloodProductStatus;
  expiration_date?: string | null;
}

export interface BloodProductUpdate {
  blood_group?: BloodGroup | null;
  component?: BloodComponent | null;
  quantity?: number | null;
  lot_number?: string | null;
  expiration_date?: string | null;
}

export interface BloodStatusUpdate {
  status: BloodProductStatus;
  quantity?: number | null;
}

// --- Reservations ---

export interface ReservationOut {
  id: string;
  organization_fhir_id: string;
  resource_type: ReservableResourceType;
  target_fhir_id: string;
  target_label?: string | null;
  quantity: number;
  reserved_for: string;
  reason?: string | null;
  status: ReservationStatus;
  expires_at?: string | null;
}

export interface ReservationCreate {
  resource_type: ReservableResourceType;
  target_fhir_id: string;
  quantity?: number;
  reserved_for: string;
  reason?: string | null;
  expires_at?: string | null;
}

// --- Alerts & Notifications ---

export interface AlertRuleOut {
  id: string;
  organization_fhir_id: string;
  resource_type: AlertResourceType;
  filter_key?: string | null;
  filter_value?: string | null;
  min_available: number;
  severity: NotificationSeverity;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AlertRuleCreate {
  resource_type: AlertResourceType;
  filter_key?: string | null;
  filter_value?: string | null;
  min_available: number;
  severity?: NotificationSeverity;
  is_active?: boolean;
}

export interface AlertRuleUpdate {
  min_available?: number | null;
  severity?: NotificationSeverity | null;
  is_active?: boolean | null;
}

export interface NotificationOut {
  id: string;
  organization_fhir_id: string;
  alert_rule_id?: string | null;
  resource_type: AlertResourceType;
  severity: NotificationSeverity;
  title: string;
  message: string;
  is_read: boolean;
  acknowledged_at?: string | null;
  acknowledged_by_user_id?: string | null;
  created_at: string;
}

// --- Audit Logs ---

export interface AuditLogOut {
  id: string;
  organization_fhir_id: string | null;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_fhir_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

// --- Dashboard Summary ---

export interface BedSummary {
  total: number;
  by_status: Record<string, number>;
}

export interface OxygenSummary {
  total: number;
  by_status: Record<string, number>;
  by_type: Record<string, number>;
}

export interface BloodSummary {
  total_units: number;
  available_units: number;
  available_by_group: Record<string, number>;
}

export interface DashboardSummaryOut {
  organization_fhir_id: string;
  ward_id?: string | null;
  beds: BedSummary;
  oxygen: OxygenSummary;
  blood: BloodSummary;
  active_reservations: number;
  unread_notifications: number;
}

// --- FastAPI Validation Errors ---

export interface ValidationError {
  loc: Array<string | number>;
  msg: string;
  type: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[] | string;
}

// --- WebSocket Events (docs/websocket-events.md) ---

export type WsSource = "internal" | "external";

export interface WsBaseEnvelope<TType extends string, TPayload> {
  type: TType;
  organization_id: string;
  timestamp: string;
  source: WsSource;
  payload: TPayload;
}

export interface IdPayload {
  id: string;
}

export interface ResourceDeletedPayload {
  id: string;
  resource_type?: string;
}

export type WsEvent =
  | { type: "PONG" }
  | WsBaseEnvelope<"CONNECTED", { status: string }>
  | WsBaseEnvelope<"WARD_CREATED" | "WARD_UPDATED", WardOut>
  | WsBaseEnvelope<"WARD_DELETED", IdPayload>
  | WsBaseEnvelope<"BED_CREATED" | "BED_UPDATED", BedOut>
  | WsBaseEnvelope<"BED_DELETED", IdPayload>
  | WsBaseEnvelope<"OXYGEN_CREATED" | "OXYGEN_UPDATED", OxygenDeviceOut>
  | WsBaseEnvelope<"OXYGEN_DELETED", IdPayload>
  | WsBaseEnvelope<"BLOOD_CREATED" | "BLOOD_UPDATED", BloodProductOut>
  | WsBaseEnvelope<"BLOOD_DELETED", IdPayload>
  | WsBaseEnvelope<"RESERVATION_CREATED" | "RESERVATION_UPDATED", ReservationOut>
  | WsBaseEnvelope<"NOTIFICATION_CREATED" | "NOTIFICATION_UPDATED", NotificationOut>
  | WsBaseEnvelope<"RESOURCE_DELETED", ResourceDeletedPayload>;

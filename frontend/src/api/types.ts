// Mirrors docs/api.md (MASTER_PROMPT section 7.1). Extended phase by phase.

export interface Health {
  status: 'ok'
  applink_mode: 'mock' | 'live'
  time: string
}

export type Role = 'farmer' | 'owner' | 'admin'
export type Language = 'bn' | 'en'

export interface User {
  id: number
  phone: string
  role: Role
  name: string
  language: Language
  is_banglalink: boolean
}

export interface UserMini {
  id: number
  name: string
  phone: string
}

export interface AuthTokens {
  access: string
  refresh: string
}

export interface AuthResponse extends AuthTokens {
  user: User
}

export interface OtpRequestResponse {
  request_id: string
  expires_in: number
  is_banglalink: boolean
  warning: null | 'non_banglalink'
}

export type OtpVerifyResponse =
  | ({ is_new: false } & AuthResponse)
  | { is_new: true; signup_token: string }

export type PowerSource = 'electric' | 'diesel'
export type SlotMinutes = 60 | 90 | 120 | 180
/** docs/BIGHA_MODE.md R13: per pump; each booking copies it at confirm. */
export type BillingMode = 'hourly' | 'per_bigha'

export interface Pump {
  id: number
  name: string
  village: string
  upazila: string
  district: string
  power_source: PowerSource
  hourly_rate: number
  slot_minutes: SlotMinutes
  open_time: string // HH:MM
  close_time: string // HH:MM
  season_start: string // YYYY-MM-DD
  season_end: string
  is_active: boolean
  slot_count: number
  owner: UserMini
  plan_active: boolean
  billing_mode: BillingMode
  bigha_rate: number | null // taka per bigha per season
  installments: 1 | 2 | 3
  billing_mode_locked: boolean // R13: active season agreement or a confirmed/running/paused booking
}

export type PumpInput = Omit<Pump, 'id' | 'slot_count' | 'owner' | 'plan_active' | 'billing_mode_locked'>

export interface Plot {
  id: number
  name: string
  area_decimal: number
  pump_id: number | null
  pump_name: string | null
  is_default: boolean
  number: number
}

export interface PlotInput {
  name: string
  area_decimal: number
  pump_id: number | null
  is_default?: boolean
}

export type SlotState = 'free' | 'taken' | 'mine' | 'past' | 'closed'

export interface Slot {
  slot_no: number
  start: string
  end: string
  state: SlotState
}

export interface SlotsResponse {
  date: string
  slots: Slot[]
}

export type BookingStatus =
  | 'requested' | 'confirmed' | 'running' | 'paused' | 'completed' | 'cancelled' | 'removed' | 'no_show'

export interface Booking {
  id: number
  code: string
  pump: { id: number; name: string }
  farmer: UserMini
  plot: { id: number; name: string; area_decimal: number }
  date: string
  slot_no: number
  slot_start: string
  slot_end: string
  status: BookingStatus
  locked_rate: number | null
  removal_reason: string
  source: 'app' | 'sms'
  is_priority: boolean
  started_at: string | null
  ended_at: string | null
  bill_id: number | null
  created_at: string
  billing_mode: BillingMode
  agreement_id: number | null
  run_seconds: number | null // run record, set on stop in both modes
  paused_seconds: number | null
  season_preview: SeasonPreview | null
}

/** Requested/confirmed bookings at per-bigha pumps: the season charge for the plot. */
export interface SeasonPreview {
  area_decimal: number
  bigha_rate: number | null
  total_taka: number | null
  installments: number
  has_agreement: boolean
}

export type TurnEventType = 'start' | 'pause' | 'resume' | 'stop'

export interface TurnEvent {
  id: number
  type: TurnEventType
  reason: string
  note: string
  effective_time: string
  source: 'app' | 'sms' | 'offline_sync' | 'system'
  clock_flag: boolean
  actor_name: string
}

export interface BookingDetail extends Booking {
  events: TurnEvent[]
}

export type PauseReason = 'power_cut' | 'pump_fault' | 'farmer_request' | 'other'

export interface Live {
  booking_id: number
  status: 'not_started' | 'running' | 'paused' | 'stopped'
  server_time: string
  run_seconds: number
  paused_seconds: number
  current_pause_seconds: number
  makeup_seconds: number
  expected_end: string
  overrun_seconds: number
  queue_position: number
  events: TurnEvent[]
  locked_rate: number | null
  estimated_amount_taka: number | null // null in per-bigha mode (no per-turn bill)
  billing_mode: BillingMode
  duplicate?: boolean
}

export interface TurnEventInput {
  type: TurnEventType
  reason?: PauseReason
  note?: string
  device_time?: string
  client_uuid?: string
}

export interface PumpDay {
  date: string
  bookings: Booking[]
  running_booking_id: number | null
}

export type BillStatus = 'pending' | 'accepted' | 'auto_accepted' | 'disputed' | 'adjusted' | 'kept'
export type BillKind = 'turn' | 'season'

export interface Bill {
  id: number
  code: string
  booking_id: number | null // null for season bills
  booking_code: string | null
  pump: { id: number; name: string }
  farmer: UserMini
  date: string // the turn's date; a season bill's issue date
  slot_no: number | null
  run_seconds: number
  paused_seconds: number
  billed_minutes: number
  original_minutes: number
  rate: number
  amount_taka: number
  original_amount_taka: number
  status: BillStatus
  claimed_minutes: number | null
  dispute_reason: string
  owner_note: string
  issued_at: string
  responded_at: string | null
  clock_flag: boolean
  is_paid: boolean
  auto_accept_at: string | null
  events: TurnEvent[]
  kind: BillKind
  agreement_id: number | null
  installment_no: number | null
  installment_count: number | null
  area_decimal: number | null // area this season bill is for
  claimed_area_decimal: number | null // R17
  due_date: string | null
  season_total_taka: number | null
}

export type AgreementStatus = 'active' | 'closed'

/** docs/BIGHA_MODE.md section 5 `Agreement`. */
export interface Agreement {
  id: number
  pump: { id: number; name: string }
  farmer: UserMini
  plot: { id: number; name: string }
  season_start: string
  season_end: string
  area_decimal: number
  original_area_decimal: number
  bigha_rate: number
  installments: number
  total_taka: number
  original_total_taka: number
  billed_taka: number
  paid_taka: number
  status: AgreementStatus
  created_at: string
  turns_count: number
  run_seconds_total: number
  hours_per_bigha: number
}

export interface AgreementTurn {
  booking_id: number
  code: string
  date: string
  slot_no: number
  run_seconds: number | null
  paused_seconds: number | null
}

export interface AgreementDetail extends Agreement {
  bills: Bill[] // the installments
  turns: AgreementTurn[]
}

export type PaymentMethod = 'cash' | 'bkash'
export type PaymentStatus = 'confirmed' | 'farmer_claimed' | 'rejected'

export interface Payment {
  id: number
  pump: { id: number; name: string }
  farmer: UserMini
  amount_taka: number
  method: PaymentMethod
  bkash_trx_id: string
  status: PaymentStatus
  note: string
  recorded_by_name: string
  created_at: string
  confirmed_at: string | null
}

export interface PaymentInput {
  pump_id: number
  farmer_id?: number
  amount_taka: number
  method: PaymentMethod
  bkash_trx_id?: string
  note?: string
  client_uuid?: string
}

export interface LedgerRow {
  pump: { id: number; name: string }
  farmer: UserMini
  agreed_taka: number
  pending_taka: number
  disputed_taka: number
  paid_taka: number
  claimed_taka: number
  balance_taka: number
  oldest_unpaid_date: string | null
}

export interface LedgerEntry {
  type: 'bill' | 'payment'
  id: number
  code?: string
  date: string
  pump: { id: number; name: string }
  amount_taka: number
  status: BillStatus | PaymentStatus
  is_paid?: boolean
  billed_minutes?: number
  method?: PaymentMethod
  kind?: BillKind
  installment_no?: number | null
  installment_count?: number | null
}

export interface LedgerResponse {
  rows: LedgerRow[]
  entries?: LedgerEntry[]
}

export interface FarmerDashboard {
  next_booking: Booking | null
  live: Live | null
  bills_to_answer: Bill[]
  ledger: LedgerRow[]
  unread: number
}

export interface OwnerDashboard {
  pumps: Pump[]
  today: Booking[]
  running: Live | null
  requests_count: number
  disputes_count: number
  pending_bills_count: number
  dues_total_taka: number
  claimed_payments_count: number
  subscription: Subscription
  unread: number
}

export interface Paged<T> {
  results: T[]
  count: number
  next: string | null
  previous: string | null
}

export interface AdminStats {
  users: Record<Role, number>
  pumps: number
  bookings_today: number
  bills_by_status: Record<BillStatus, number>
  sms: { sent: number; failed: number; received: number }
  subscriptions: Record<SubscriptionStatus, number>
  applink_base_size: number | null
}

export interface AdminUser extends User {
  is_active: boolean
  date_joined: string
}

export interface AuditEntry {
  id: number
  created_at: string
  actor_name: string
  action: string
  object_type: string
  object_id: string
  before: Record<string, unknown>
  after: Record<string, unknown>
  source: string
}

export interface BookingQuery {
  date?: string
  status?: string
  pump?: number
  upcoming?: boolean
}

export interface AppNotification {
  id: number
  kind: string
  params: Record<string, string | number | boolean | null>
  read_at: string | null
  created_at: string
}

export type SubscriptionStatus = 'UNREGISTERED' | 'PENDING' | 'REGISTERED'

export interface Subscription {
  status: SubscriptionStatus
  frequency: string
  last_charged_date: string
  last_charged_amount: string
  last_notified_at: string | null
  price_taka: number
}

export interface ListResponse<T> {
  results: T[]
}

// --- dev tools (/api/dev/*) ---

export type SmsDirection = 'in' | 'out'
export type SmsStatus = 'queued' | 'sent' | 'failed' | 'received'

export interface SmsMessage {
  id: number
  direction: SmsDirection
  phone: string
  body: string
  status: SmsStatus
  delivery_status: string
  kind: string
  mode: 'mock' | 'live'
  error: string
  retries: number
  user_name: string
  created_at: string
}

export type JobCounts = Record<string, number>

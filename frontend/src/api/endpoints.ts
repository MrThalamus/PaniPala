import { apiFetch } from './client.ts'
import type {
  Agreement,
  AgreementDetail,
  AdminStats,
  AdminUser,
  AuditEntry,
  FarmerDashboard,
  OwnerDashboard,
  Paged,
  AppNotification,
  AuthResponse,
  Bill,
  Booking,
  LedgerResponse,
  LedgerRow,
  Live,
  Payment,
  PaymentInput,
  UserMini,
  PumpDay,
  TurnEventInput,
  BookingDetail,
  BookingQuery,
  Health,
  JobCounts,
  Language,
  ListResponse,
  OtpRequestResponse,
  OtpVerifyResponse,
  Plot,
  PlotInput,
  Pump,
  PumpInput,
  SlotsResponse,
  SmsMessage,
  Subscription,
  SubscriptionStatus,
  User,
} from './types.ts'

export const health = () => apiFetch<Health>('health/')

// --- auth ---
export const otpRequest = (phone: string) =>
  apiFetch<OtpRequestResponse>('auth/otp/request/', { method: 'POST', body: { phone } })

export const otpVerify = (request_id: string, code: string) =>
  apiFetch<OtpVerifyResponse>('auth/otp/verify/', { method: 'POST', body: { request_id, code } })

export const register = (body: { signup_token: string; role: 'farmer' | 'owner'; name: string; language: Language }) =>
  apiFetch<AuthResponse>('auth/register/', { method: 'POST', body })

export const adminLogin = (phone: string, password: string) =>
  apiFetch<AuthResponse>('auth/admin-login/', { method: 'POST', body: { phone, password } })

export const getMe = () => apiFetch<User>('me/')

export const patchMe = (body: Partial<Pick<User, 'name' | 'language'>>) =>
  apiFetch<User>('me/', { method: 'PATCH', body })

// --- pumps & plots ---
export const listPumps = (q?: string) =>
  apiFetch<ListResponse<Pump>>(`pumps/${q ? `?q=${encodeURIComponent(q)}` : ''}`)

export const getPump = (id: number) => apiFetch<Pump>(`pumps/${id}/`)

export const createPump = (body: PumpInput) => apiFetch<Pump>('pumps/', { method: 'POST', body })

export const updatePump = (id: number, body: Partial<PumpInput>) =>
  apiFetch<Pump>(`pumps/${id}/`, { method: 'PATCH', body })

export const pumpSlots = (id: number, date: string) =>
  apiFetch<SlotsResponse>(`pumps/${id}/slots/?date=${encodeURIComponent(date)}`)

export const listPlots = () => apiFetch<ListResponse<Plot>>('plots/')

export const createPlot = (body: PlotInput) => apiFetch<Plot>('plots/', { method: 'POST', body })

export const updatePlot = (id: number, body: Partial<PlotInput>) =>
  apiFetch<Plot>(`plots/${id}/`, { method: 'PATCH', body })

export const deletePlot = (id: number) => apiFetch<null>(`plots/${id}/`, { method: 'DELETE' })

// --- bookings ---
export const listBookings = (q: BookingQuery = {}) => {
  const p = new URLSearchParams()
  if (q.date) p.set('date', q.date)
  if (q.status) p.set('status', q.status)
  if (q.pump) p.set('pump', String(q.pump))
  if (q.upcoming) p.set('upcoming', '1')
  const qs = p.toString()
  return apiFetch<ListResponse<Booking>>(`bookings/${qs ? `?${qs}` : ''}`)
}

export const createBooking = (body: { pump_id: number; plot_id: number; date: string; slot_no: number }) =>
  apiFetch<Booking>('bookings/', { method: 'POST', body })

export const getBooking = (id: number) => apiFetch<BookingDetail>(`bookings/${id}/`)

export const confirmBooking = (id: number) => apiFetch<Booking>(`bookings/${id}/confirm/`, { method: 'POST' })

export const removeBooking = (id: number, reason: string) =>
  apiFetch<Booking>(`bookings/${id}/remove/`, { method: 'POST', body: { reason } })

export const cancelBooking = (id: number) => apiFetch<Booking>(`bookings/${id}/cancel/`, { method: 'POST' })

export const noShowBooking = (id: number) => apiFetch<Booking>(`bookings/${id}/no-show/`, { method: 'POST' })

// --- turns ---
export const getLive = (id: number) => apiFetch<Live>(`bookings/${id}/live/`)

export const postTurnEvent = (id: number, body: TurnEventInput) =>
  apiFetch<Live>(`bookings/${id}/events/`, { method: 'POST', body })

export const pumpDay = (pumpId: number, date?: string) =>
  apiFetch<PumpDay>(`pumps/${pumpId}/day/${date ? `?date=${encodeURIComponent(date)}` : ''}`)

// --- bills ---
export const listBills = (q: { status?: string; pump?: number; farmer?: number } = {}) => {
  const p = new URLSearchParams()
  if (q.status) p.set('status', q.status)
  if (q.pump) p.set('pump', String(q.pump))
  if (q.farmer) p.set('farmer', String(q.farmer))
  const qs = p.toString()
  return apiFetch<ListResponse<Bill>>(`bills/${qs ? `?${qs}` : ''}`)
}

export const getBill = (id: number) => apiFetch<Bill>(`bills/${id}/`)

export const acceptBill = (id: number) => apiFetch<Bill>(`bills/${id}/accept/`, { method: 'POST' })

export const disputeBill = (id: number, claimed_minutes: number, reason: string) =>
  apiFetch<Bill>(`bills/${id}/dispute/`, { method: 'POST', body: { claimed_minutes, reason } })

/** R17: a season bill is disputed with the plot size the farmer claims, in decimal. */
export const disputeSeasonBill = (id: number, claimed_area_decimal: number, reason: string) =>
  apiFetch<Bill>(`bills/${id}/dispute/`, { method: 'POST', body: { claimed_area_decimal, reason } })

// --- season agreements (per-bigha mode) ---
export const listAgreements = (q: { pump?: number; farmer?: number; status?: string } = {}) => {
  const p = new URLSearchParams()
  if (q.pump) p.set('pump', String(q.pump))
  if (q.farmer) p.set('farmer', String(q.farmer))
  if (q.status) p.set('status', q.status)
  const qs = p.toString()
  return apiFetch<ListResponse<Agreement>>(`agreements/${qs ? `?${qs}` : ''}`)
}

export const getAgreement = (id: number) => apiFetch<AgreementDetail>(`agreements/${id}/`)

export const resolveBill = (id: number, action: 'adjust' | 'keep', note: string) =>
  apiFetch<Bill>(`bills/${id}/resolve/`, { method: 'POST', body: { action, note } })

// --- payments, ledger, dues ---
export const listPayments = (q: { pump?: number; farmer?: number; status?: string } = {}) => {
  const p = new URLSearchParams()
  if (q.pump) p.set('pump', String(q.pump))
  if (q.farmer) p.set('farmer', String(q.farmer))
  if (q.status) p.set('status', q.status)
  const qs = p.toString()
  return apiFetch<ListResponse<Payment>>(`payments/${qs ? `?${qs}` : ''}`)
}

export const createPayment = (body: PaymentInput) => apiFetch<Payment>('payments/', { method: 'POST', body })

export const confirmPayment = (id: number) => apiFetch<Payment>(`payments/${id}/confirm/`, { method: 'POST' })

export const rejectPayment = (id: number) => apiFetch<Payment>(`payments/${id}/reject/`, { method: 'POST' })

export const pumpFarmers = (pumpId: number) => apiFetch<ListResponse<UserMini>>(`pumps/${pumpId}/farmers/`)

export const getLedger = (q: { pump?: number; farmer?: number } = {}) => {
  const p = new URLSearchParams()
  if (q.pump) p.set('pump', String(q.pump))
  if (q.farmer) p.set('farmer', String(q.farmer))
  const qs = p.toString()
  return apiFetch<LedgerResponse>(`ledger/${qs ? `?${qs}` : ''}`)
}

export const getDues = (pump?: number) => apiFetch<ListResponse<LedgerRow>>(`dues/${pump ? `?pump=${pump}` : ''}`)

export const remindDues = (pump_id: number, farmer_id: number) =>
  apiFetch<{ ok: true }>('dues/remind/', { method: 'POST', body: { pump_id, farmer_id } })

// --- owner plan (Applink Subscription) ---
export const getSubscription = () => apiFetch<Subscription>('subscription/')

export const subscribePlan = () => apiFetch<Subscription>('subscription/subscribe/', { method: 'POST' })

export const unsubscribePlan = () => apiFetch<Subscription>('subscription/unsubscribe/', { method: 'POST' })

export const refreshSubscription = () => apiFetch<Subscription>('subscription/refresh/', { method: 'POST' })

// --- dashboards & admin ---
export const farmerDashboard = () => apiFetch<FarmerDashboard>('dashboard/farmer/')

export const ownerDashboard = () => apiFetch<OwnerDashboard>('dashboard/owner/')

export const adminStats = () => apiFetch<AdminStats>('admin/stats/')

const paged = (path: string, params: Record<string, string | number | undefined>) => {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') p.set(k, String(v))
  const qs = p.toString()
  return `${path}${qs ? `?${qs}` : ''}`
}

export const adminUsers = (q: { role?: string; q?: string; page?: number }) =>
  apiFetch<Paged<AdminUser>>(paged('admin/users/', q))

export const adminSetActive = (id: number, is_active: boolean) =>
  apiFetch<AdminUser>(`admin/users/${id}/`, { method: 'PATCH', body: { is_active } })

export const adminPumps = (page = 1) => apiFetch<Paged<Pump>>(paged('admin/pumps/', { page }))

export const adminSms = (q: { phone?: string; page?: number }) => apiFetch<Paged<SmsMessage>>(paged('admin/sms/', q))

export const adminAudit = (page = 1) => apiFetch<Paged<AuditEntry>>(paged('admin/audit/', { page }))

// --- notifications ---
export const listNotifications = () => apiFetch<ListResponse<AppNotification>>('notifications/')

export const readAllNotifications = () => apiFetch<{ ok: true }>('notifications/read-all/', { method: 'POST' })

// --- dev tools ---
export const devSms = (phone?: string) =>
  apiFetch<ListResponse<SmsMessage>>(`dev/sms/${phone ? `?phone=${encodeURIComponent(phone)}` : ''}`)

export const devSmsInbound = (phone: string, message: string) =>
  apiFetch<{ reply: string }>('dev/sms/inbound/', { method: 'POST', body: { phone, message } })

export const devSubscriptionNotify = (phone: string, status: SubscriptionStatus) =>
  apiFetch<Subscription>('dev/subscription/notify/', { method: 'POST', body: { phone, status } })

export const devRunJobs = () => apiFetch<JobCounts>('dev/run-jobs/', { method: 'POST' })

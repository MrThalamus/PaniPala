import { apiFetch } from './client.ts'
import type {
  AuthResponse,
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

// --- dev tools ---
export const devSms = (phone?: string) =>
  apiFetch<ListResponse<SmsMessage>>(`dev/sms/${phone ? `?phone=${encodeURIComponent(phone)}` : ''}`)

export const devSmsInbound = (phone: string, message: string) =>
  apiFetch<{ reply: string }>('dev/sms/inbound/', { method: 'POST', body: { phone, message } })

export const devSubscriptionNotify = (phone: string, status: SubscriptionStatus) =>
  apiFetch<Subscription>('dev/subscription/notify/', { method: 'POST', body: { phone, status } })

export const devRunJobs = () => apiFetch<JobCounts>('dev/run-jobs/', { method: 'POST' })

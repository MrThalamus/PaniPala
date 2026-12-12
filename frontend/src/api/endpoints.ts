import { apiFetch } from './client.ts'
import type {
  AuthResponse,
  Health,
  JobCounts,
  Language,
  ListResponse,
  OtpRequestResponse,
  OtpVerifyResponse,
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

// --- dev tools ---
export const devSms = (phone?: string) =>
  apiFetch<ListResponse<SmsMessage>>(`dev/sms/${phone ? `?phone=${encodeURIComponent(phone)}` : ''}`)

export const devSmsInbound = (phone: string, message: string) =>
  apiFetch<{ reply: string }>('dev/sms/inbound/', { method: 'POST', body: { phone, message } })

export const devSubscriptionNotify = (phone: string, status: SubscriptionStatus) =>
  apiFetch<Subscription>('dev/subscription/notify/', { method: 'POST', body: { phone, status } })

export const devRunJobs = () => apiFetch<JobCounts>('dev/run-jobs/', { method: 'POST' })

import { apiFetch } from './client.ts'
import type { Health, JobCounts, ListResponse, SmsMessage, Subscription, SubscriptionStatus } from './types.ts'

export const health = () => apiFetch<Health>('health/')

// --- dev tools ---
export const devSms = (phone?: string) =>
  apiFetch<ListResponse<SmsMessage>>(`dev/sms/${phone ? `?phone=${encodeURIComponent(phone)}` : ''}`)

export const devSmsInbound = (phone: string, message: string) =>
  apiFetch<{ reply: string }>('dev/sms/inbound/', { method: 'POST', body: { phone, message } })

export const devSubscriptionNotify = (phone: string, status: SubscriptionStatus) =>
  apiFetch<Subscription>('dev/subscription/notify/', { method: 'POST', body: { phone, status } })

export const devRunJobs = () => apiFetch<JobCounts>('dev/run-jobs/', { method: 'POST' })

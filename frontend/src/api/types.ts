// Mirrors docs/api.md (MASTER_PROMPT section 7.1). Extended phase by phase.

export interface Health {
  status: 'ok'
  applink_mode: 'mock' | 'live'
  time: string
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

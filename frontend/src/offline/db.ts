import Dexie, { type Table } from 'dexie'

/** Persisted TanStack Query entry (offline read cache). */
export interface CacheRow {
  key: string // JSON of the query key
  queryKey: unknown[]
  data: unknown
  updatedAt: number
}

export type OutboxKind = 'turn_event' | 'bill_accept' | 'bill_dispute' | 'payment_record'
export type OutboxStatus = 'queued' | 'sent' | 'failed'

/** An action taken offline, sent later to POST /api/sync in creation order (MASTER_PROMPT 10.5). */
export interface OutboxItem {
  client_uuid: string
  kind: OutboxKind
  payload: Record<string, unknown>
  device_time: string // ISO, when the action happened on this device
  created_at: number // epoch ms
  seq: number // tie-breaker for items created in the same millisecond
  status: OutboxStatus
  error_code?: string
}

class PaniPalaDB extends Dexie {
  queryCache!: Table<CacheRow, string>
  outbox!: Table<OutboxItem, string>

  constructor() {
    super('panipala')
    this.version(1).stores({
      queryCache: 'key, updatedAt',
      outbox: 'client_uuid, status, created_at',
    })
  }
}

let instance: PaniPalaDB | null = null

/** Opened lazily so pure helpers (and tests) never need IndexedDB. */
export function db(): PaniPalaDB {
  instance ??= new PaniPalaDB()
  return instance
}

// Outbox: actions taken while offline (or when a request fails with a network error) are queued in
// IndexedDB and synced later in creation order. Pure helpers are exported for tests.

import { ApiError } from '../api/client.ts'
import type { Live, TurnEvent, TurnEventType } from '../api/types.ts'
import { newUuid } from '../api/uuid.ts'
import { amountFor, liveState, type Ev } from '../lib/billing.ts'
import { db, type OutboxItem, type OutboxKind } from './db.ts'

export const OUTBOX_EVENT = 'panipala:outbox'

let seqCounter = 0

export function newItem(kind: OutboxKind, payload: Record<string, unknown>, now = new Date(), clientUuid = newUuid()): OutboxItem {
  return {
    client_uuid: clientUuid,
    kind,
    payload,
    device_time: now.toISOString(),
    created_at: now.getTime(),
    seq: seqCounter++,
    status: 'queued',
  }
}

/** Creation order: created_at, then seq. */
export function sortForSync(items: OutboxItem[]): OutboxItem[] {
  return [...items].sort((a, b) => a.created_at - b.created_at || a.seq - b.seq)
}

export function queuedTurnEvents(items: OutboxItem[], bookingId: number): OutboxItem[] {
  return sortForSync(items.filter((i) => i.status === 'queued' && i.kind === 'turn_event' && i.payload.booking_id === bookingId))
}

const ms = (iso: string) => new Date(iso).getTime()

/**
 * The live view a user should see: the last server snapshot plus their queued (not yet synced) turn events,
 * recomputed with the same engine as the server (lib/billing.ts). Falls back to the snapshot if the
 * combined sequence is invalid.
 */
export function applyQueued(live: Live, queued: OutboxItem[], now: Date, slotStart: string, slotEnd: string): Live {
  if (queued.length === 0) return live
  const local: TurnEvent[] = sortForSync(queued).map((q, i) => ({
    id: -(i + 1),
    type: q.payload.type as TurnEventType,
    reason: String(q.payload.reason ?? ''),
    note: String(q.payload.note ?? ''),
    effective_time: q.device_time,
    source: 'offline_sync',
    clock_flag: false,
    actor_name: '',
  }))
  const events = [...live.events, ...local].sort((a, b) => ms(a.effective_time) - ms(b.effective_time))
  const evs: Ev[] = events.map((e) => ({ type: e.type, at: e.effective_time, reason: e.reason }))
  let st
  try {
    st = liveState(evs, now, slotStart, slotEnd)
  } catch {
    return live
  }
  return {
    ...live,
    status: st.status,
    server_time: now.toISOString(),
    run_seconds: st.run_seconds,
    paused_seconds: st.paused_seconds,
    current_pause_seconds: st.current_pause_seconds,
    makeup_seconds: st.makeup_seconds,
    expected_end: st.expected_end.toISOString(),
    overrun_seconds: st.overrun_seconds,
    queue_position: st.status === 'running' || st.status === 'paused' ? 0 : live.queue_position,
    events,
    estimated_amount_taka: live.billing_mode === 'per_bigha'
      ? null // per-bigha turns have no per-turn bill
      : amountFor(Math.floor(st.run_seconds / 60), live.locked_rate ?? 0),
  }
}

// --- IndexedDB operations ----------------------------------------------------------------------------

function changed() {
  window.dispatchEvent(new Event(OUTBOX_EVENT))
}

export async function enqueue(item: OutboxItem): Promise<OutboxItem> {
  await db().outbox.put(item)
  changed()
  return item
}

export async function listOutbox(): Promise<OutboxItem[]> {
  return sortForSync(await db().outbox.toArray())
}

export async function removeItems(ids: string[]): Promise<void> {
  if (ids.length === 0) return
  await db().outbox.bulkDelete(ids)
  changed()
}

export async function markFailed(id: string, errorCode: string): Promise<void> {
  await db().outbox.update(id, { status: 'failed', error_code: errorCode })
  changed()
}

export async function discard(id: string): Promise<void> {
  await removeItems([id])
}

export async function clearOutbox(): Promise<void> {
  await db().outbox.clear()
  changed()
}

export function isNetworkError(err: unknown): boolean {
  return err instanceof ApiError && err.status === 0
}

export type QueuedOr<T> = { queued: true; item: OutboxItem } | { queued: false; data: T }

/**
 * Run `online(clientUuid, deviceTime)` now, or queue the action when offline / on a network error.
 * The same client_uuid is used either way, so a request that reached the server is never applied twice.
 */
export async function runOrQueue<T>(kind: OutboxKind, payload: Record<string, unknown>,
  online: (clientUuid: string, deviceTime: string) => Promise<T>): Promise<QueuedOr<T>> {
  const item = newItem(kind, payload)
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return { queued: true, item: await enqueue(item) }
  }
  try {
    return { queued: false, data: await online(item.client_uuid, item.device_time) }
  } catch (err) {
    if (isNetworkError(err)) return { queued: true, item: await enqueue(item) }
    throw err
  }
}

// Sends queued outbox actions to POST /api/sync: on the `online` event, on app start and every 30 s.

import type { QueryClient } from '@tanstack/react-query'
import { apiFetch, tokens } from '../api/client.ts'
import { isNetworkError, listOutbox, markFailed, removeItems } from './outbox.ts'

const EVERY_MS = 30_000

interface SyncResult {
  client_uuid: string
  ok: boolean
  error_code?: string
  data?: unknown
}

let running = false

export async function syncNow(queryClient: QueryClient): Promise<void> {
  if (running || !tokens.access()) return
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return
  running = true
  try {
    const queued = (await listOutbox()).filter((i) => i.status === 'queued')
    if (queued.length === 0) return
    const actions = queued.map(({ client_uuid, kind, payload, device_time }) => ({ client_uuid, kind, payload, device_time }))
    let results: SyncResult[]
    try {
      results = (await apiFetch<{ results: SyncResult[] }>('sync/', { method: 'POST', body: { actions } })).results
    } catch (err) {
      if (isNetworkError(err)) return // still offline: keep everything queued
      throw err
    }
    const done = results.filter((r) => r.ok).map((r) => r.client_uuid)
    await removeItems(done)
    for (const r of results.filter((x) => !x.ok)) await markFailed(r.client_uuid, r.error_code ?? 'generic')
    if (results.length > 0) await queryClient.invalidateQueries()
  } finally {
    running = false
  }
}

export function startSync(queryClient: QueryClient): () => void {
  const run = () => { void syncNow(queryClient).catch(() => undefined) }
  window.addEventListener('online', run)
  const timer = window.setInterval(run, EVERY_MS)
  run()
  return () => {
    window.removeEventListener('online', run)
    window.clearInterval(timer)
  }
}

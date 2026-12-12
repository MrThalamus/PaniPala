// Persists selected TanStack Query results to IndexedDB so the app has data after a reload offline.
// Keys: dashboard, bookings, bills, ledger, pumps/day, plots (MASTER_PROMPT 10.5). Max age 7 days.

import type { QueryClient, QueryKey } from '@tanstack/react-query'
import { db } from './db.ts'

const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000
const ROOTS = new Set(['dashboard', 'bookings', 'bills', 'ledger', 'plots'])

export function isPersisted(key: QueryKey): boolean {
  const root = key[0]
  if (typeof root !== 'string') return false
  if (ROOTS.has(root)) return true
  return root === 'pumps' && key.includes('day') // the owner's day sheet only
}

export async function hydrate(queryClient: QueryClient): Promise<void> {
  const cutoff = Date.now() - MAX_AGE_MS
  const rows = await db().queryCache.toArray()
  const expired: string[] = []
  for (const row of rows) {
    if (row.updatedAt < cutoff) expired.push(row.key)
    else queryClient.setQueryData(row.queryKey, row.data, { updatedAt: row.updatedAt })
  }
  if (expired.length) await db().queryCache.bulkDelete(expired)
}

export function persist(queryClient: QueryClient): () => void {
  return queryClient.getQueryCache().subscribe((event) => {
    if (event.type !== 'updated' || event.action.type !== 'success') return
    const { queryKey } = event.query
    if (!isPersisted(queryKey)) return
    void db().queryCache.put({
      key: JSON.stringify(queryKey),
      queryKey: [...queryKey],
      data: event.query.state.data,
      updatedAt: event.query.state.dataUpdatedAt || Date.now(),
    }).catch(() => undefined)
  })
}

export async function clearPersisted(): Promise<void> {
  await db().queryCache.clear()
}

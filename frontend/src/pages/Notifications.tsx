import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { listNotifications, readAllNotifications } from '../api/endpoints.ts'
import { errorMessage } from '../api/errors.ts'
import type { AppNotification } from '../api/types.ts'
import { useAuth } from '../auth/AuthContext.tsx'
import EmptyState from '../components/ui/EmptyState.tsx'
import SkeletonList from '../components/ui/Skeleton.tsx'
import { date as fmtDate, dateTime, digits, taka } from '../i18n/format.ts'

/** Format notification params for display (dates, Bangla digits, taka). */
function displayParams(p: AppNotification['params'], lang: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(p)) {
    if (v === null || v === undefined) continue
    if (k === 'date' && typeof v === 'string') out[k] = fmtDate(v, lang)
    else if (k === 'rate' || k === 'amount' || k === 'balance' || k === 'total') out[k] = taka(Number(v), lang)
    else if (k === 'reason' || k === 'pump' || k === 'farmer' || k === 'booking_code' || k === 'code') out[k] = String(v)
    else out[k] = digits(String(v), lang)
  }
  return out
}

function linkFor(n: AppNotification, role: string): string | null {
  if (n.params.mode === 'season' && n.params.bill_id) return `/${role === 'farmer' ? 'f' : 'o'}/bills/${n.params.bill_id}`
  const id = n.params.booking_id
  if (!id) return null
  if (role === 'farmer') return `/f/bookings/${id}`
  if (n.kind === 'booking_requested') return '/o/inbox'
  return null
}

export default function Notifications() {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const qc = useQueryClient()
  const notes = useQuery({ queryKey: ['notifications'], queryFn: listNotifications })
  const [unreadIds, setUnreadIds] = useState<Set<number> | null>(null)
  const readAll = useMutation({
    mutationFn: readAllNotifications,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  })

  // Opening the page marks everything as read; keep highlighting what was new on arrival.
  useEffect(() => {
    if (notes.data && unreadIds === null) {
      const ids = new Set(notes.data.results.filter((n) => !n.read_at).map((n) => n.id))
      setUnreadIds(ids)
      if (ids.size > 0) readAll.mutate()
    }
  }, [notes.data, unreadIds, readAll])

  if (notes.isPending) return <SkeletonList />
  if (notes.isError) return <p className="text-red-700">{errorMessage(t, notes.error)}</p>
  const list = notes.data.results

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.notifications')}</h1>
      {list.length === 0 && <EmptyState title={t('notifications.empty')} />}
      <ul className="space-y-2">
        {list.map((n) => {
          // Per-bigha season notifications carry mode="season" and use the "<kind>_season" text when there is one.
          const key = n.params.mode === 'season' && i18n.exists(`notif.${n.kind}_season`) ? `${n.kind}_season` : n.kind
          const text = t(`notif.${key}`, { ...displayParams(n.params, i18n.language), defaultValue: t('notifications.unknown') })
          const href = user ? linkFor(n, user.role) : null
          const isNew = unreadIds?.has(n.id)
          const body = (
            <>
              <p className={isNew ? 'font-semibold' : ''}>{text}</p>
              <p className="mt-1 text-xs text-slate-500">{dateTime(n.created_at, i18n.language)}</p>
            </>
          )
          const cls = `block rounded-xl border p-3 ${isNew ? 'border-emerald-300 bg-emerald-50' : 'border-slate-200 bg-white'}`
          return (
            <li key={n.id}>
              {href ? <Link to={href} className={`${cls} hover:border-emerald-400`}>{body}</Link> : <div className={cls}>{body}</div>}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { listPumps, noShowBooking, postTurnEvent, pumpDay } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { Booking } from '../../api/types.ts'
import { newUuid } from '../../api/uuid.ts'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Select from '../../components/ui/Select.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { date as fmtDate, timeOf, todayDhaka } from '../../i18n/format.ts'

const POLL_MS = Number(import.meta.env.VITE_POLL_MS ?? 5000)

function Row({ b }: { b: Booking }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const navigate = useNavigate()
  const qc = useQueryClient()
  const start = useMutation({
    mutationFn: () => postTurnEvent(b.id, { type: 'start', device_time: new Date().toISOString(), client_uuid: newUuid() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['pumps'] })
      navigate(`/o/turn/${b.id}`)
    },
  })
  const noShow = useMutation({
    mutationFn: () => noShowBooking(b.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['pumps'] }),
  })
  const err = start.error ?? noShow.error
  const active = b.status === 'running' || b.status === 'paused'
  return (
    <li className={`rounded-xl border bg-white p-4 shadow-sm ${active ? 'border-blue-300' : 'border-slate-200'}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-mono text-lg font-semibold">{timeOf(b.slot_start, lang)}⁠–⁠{timeOf(b.slot_end, lang)}</p>
        <div className="flex gap-1.5">
          {b.is_priority && <Badge tone="blue">{t('inbox.priority')}</Badge>}
          <BookingStatusBadge status={b.status} />
        </div>
      </div>
      <p className="mt-1 font-medium">{b.farmer.name} <span className="font-normal text-slate-500">· {b.plot.name}</span></p>
      {err && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage(t, err)}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {b.status === 'confirmed' && (
          <>
            <Button onClick={() => start.mutate()} disabled={start.isPending}>{t('turn.start')}</Button>
            <Button variant="secondary" onClick={() => noShow.mutate()} disabled={noShow.isPending}>{t('turn.no_show')}</Button>
          </>
        )}
        {active && (
          <Link to={`/o/turn/${b.id}`} className="inline-flex min-h-11 items-center rounded-lg bg-blue-700 px-4 font-semibold text-white">
            {t('turn.open')}
          </Link>
        )}
        {b.status === 'requested' && (
          <Link to="/o/inbox" className="inline-flex min-h-11 items-center font-semibold text-emerald-700">{t('today.in_inbox')}</Link>
        )}
        {b.status === 'completed' && (
          <Link to={`/o/turn/${b.id}`} className="inline-flex min-h-11 items-center font-semibold text-emerald-700">{t('today.view_bill')}</Link>
        )}
      </div>
    </li>
  )
}

export default function Today() {
  const { t, i18n } = useTranslation()
  const pumps = useQuery({ queryKey: ['pumps'], queryFn: () => listPumps() })
  const [chosen, setChosen] = useState<number | null>(null)
  const pumpId = chosen ?? pumps.data?.results[0]?.id ?? null
  const today = todayDhaka()
  const day = useQuery({
    queryKey: ['pumps', pumpId, 'day', today],
    queryFn: () => pumpDay(pumpId!, today),
    enabled: pumpId !== null,
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
  })

  if (pumps.isPending) return <SkeletonList />
  if (pumps.isError) return <p className="text-red-700">{errorMessage(t, pumps.error)}</p>
  const list = pumps.data.results
  if (list.length === 0) {
    return <EmptyState title={t('today.no_pump')} action={<Link to="/o/pumps/new" className="font-semibold text-emerald-700">{t('pump.create')}</Link>} />
  }
  const bookings = day.data?.bookings ?? []

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-emerald-800">{t('today.title')}</h1>
        <p className="text-slate-600">{fmtDate(today, i18n.language)}</p>
      </div>
      {list.length > 1 && (
        <Select label={t('book.pump')} value={pumpId ?? ''} onChange={(e) => setChosen(Number(e.target.value))} className="sm:max-w-sm">
          {list.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
      )}
      {day.data?.running_booking_id && (
        <Link to={`/o/turn/${day.data.running_booking_id}`}
              className="flex min-h-12 items-center justify-between rounded-xl bg-blue-700 px-4 py-3 font-semibold text-white">
          <span>{t('today.running_now')}</span><span aria-hidden="true">→</span>
        </Link>
      )}
      {day.isPending && <SkeletonList />}
      {day.isError && <p className="text-red-700">{errorMessage(t, day.error)}</p>}
      {day.data && bookings.length === 0 && <EmptyState title={t('today.empty')} />}
      {bookings.length > 0 && <ul className="grid gap-3 lg:grid-cols-2">{bookings.map((b) => <Row key={b.id} b={b} />)}</ul>}
    </div>
  )
}

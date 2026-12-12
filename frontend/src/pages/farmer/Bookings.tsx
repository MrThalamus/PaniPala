import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { listBookings } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { Booking } from '../../api/types.ts'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { date as fmtDate, timeOf, todayDhaka } from '../../i18n/format.ts'

const OPEN = ['requested', 'confirmed', 'running', 'paused']

export function isUpcoming(b: Booking, today: string): boolean {
  return OPEN.includes(b.status) && b.date >= today
}

function BookingRow({ b }: { b: Booking }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  return (
    <li>
      <Link to={`/f/bookings/${b.id}`}
            className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-emerald-300">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-semibold">{fmtDate(b.date, lang)} · {timeOf(b.slot_start, lang)}⁠–⁠{timeOf(b.slot_end, lang)}</p>
          <BookingStatusBadge status={b.status} />
        </div>
        <p className="mt-1 text-slate-600">{b.pump.name} · {b.plot.name}</p>
        <p className="mt-1 font-mono text-sm text-slate-500">{t('booking.code', { code: b.code })}</p>
      </Link>
    </li>
  )
}

export default function Bookings() {
  const { t } = useTranslation()
  const [tab, setTab] = useState<'upcoming' | 'past'>('upcoming')
  const bookings = useQuery({ queryKey: ['bookings', 'mine'], queryFn: () => listBookings() })
  const today = todayDhaka()
  const all = bookings.data?.results ?? []
  const upcoming = all.filter((b) => isUpcoming(b, today))
  const past = all.filter((b) => !isUpcoming(b, today)).reverse()
  const list = tab === 'upcoming' ? upcoming : past

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold text-emerald-800">{t('nav.bookings')}</h1>
        <Link to="/f/book" className="inline-flex min-h-11 items-center rounded-lg bg-emerald-700 px-4 font-semibold text-white">
          + {t('book.title')}
        </Link>
      </div>
      <div role="tablist" className="grid grid-cols-2 rounded-xl bg-slate-100 p-1">
        {(['upcoming', 'past'] as const).map((k) => (
          <button key={k} role="tab" type="button" aria-selected={tab === k} onClick={() => setTab(k)}
                  className={`min-h-11 rounded-lg font-semibold ${tab === k ? 'bg-white text-emerald-800 shadow-sm' : 'text-slate-600'}`}>
            {t(`bookings.${k}`)}
          </button>
        ))}
      </div>
      {bookings.isPending && <SkeletonList />}
      {bookings.isError && <p className="text-red-700">{errorMessage(t, bookings.error)}</p>}
      {bookings.data && list.length === 0 && (
        <EmptyState title={t(tab === 'upcoming' ? 'bookings.empty_upcoming' : 'bookings.empty_past')} />
      )}
      {list.length > 0 && <ul className="space-y-3">{list.map((b) => <BookingRow key={b.id} b={b} />)}</ul>}
    </div>
  )
}

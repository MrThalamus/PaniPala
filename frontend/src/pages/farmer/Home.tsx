import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { acceptBill, farmerDashboard } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { Bill } from '../../api/types.ts'
import { useAuth } from '../../auth/AuthContext.tsx'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import TurnTimer from '../../components/TurnTimer.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { date as fmtDate, num, taka, timeOf } from '../../i18n/format.ts'

const POLL_MS = Number(import.meta.env.VITE_POLL_MS ?? 5000)
const linkBtn = 'inline-flex min-h-11 items-center justify-center rounded-lg px-4 font-semibold'

function BillToAnswer({ bill }: { bill: Bill }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const qc = useQueryClient()
  const accept = useMutation({
    mutationFn: () => acceptBill(bill.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dashboard'] }),
  })
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-3">
      <div className="min-w-0">
        <p className="font-semibold">{t('bill.title', { code: bill.code })} · {taka(bill.amount_taka, lang)}</p>
        <p className="text-sm text-slate-600">
          {fmtDate(bill.date, lang)} · {bill.kind === 'season'
            ? t('season.installment', { k: num(bill.installment_no ?? 1, lang), n: num(bill.installment_count ?? 1, lang) })
            : t('bill.minutes', { n: num(bill.billed_minutes, lang) })}
          {bill.status === 'kept' && ` · ${t('status.bill.kept')}`}
        </p>
        {accept.isError && <p role="alert" className="text-sm text-red-700">{errorMessage(t, accept.error)}</p>}
      </div>
      <div className="flex gap-2">
        <Link to={`/f/bills/${bill.id}`} className={`${linkBtn} border border-slate-300 text-slate-800`}>{t('home.details')}</Link>
        <Button onClick={() => accept.mutate()} disabled={accept.isPending}>✓ {t('home.accept')}</Button>
      </div>
    </li>
  )
}

export default function FarmerHome() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { user } = useAuth()
  const dash = useQuery({
    queryKey: ['dashboard', 'farmer'],
    queryFn: farmerDashboard,
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
  })
  if (dash.isPending) return <SkeletonList />
  if (dash.isError) return <p className="text-red-700">{errorMessage(t, dash.error)}</p>
  const { next_booking: next, live, bills_to_answer: bills, ledger } = dash.data
  const active = live && (live.status === 'running' || live.status === 'paused')

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('home.welcome', { name: user?.name })}</h1>

      <Card title={t('home.next_turn')}>
        {next ? (
          <Link to={`/f/bookings/${next.id}`} className="block">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-lg font-semibold">{fmtDate(next.date, lang)} · {timeOf(next.slot_start, lang)}⁠–⁠{timeOf(next.slot_end, lang)}</p>
              <BookingStatusBadge status={next.status} />
            </div>
            <p className="text-slate-600">{next.pump.name} · {next.plot.name}</p>
            {active && <div className="mt-4"><TurnTimer live={live} fetchedAt={dash.dataUpdatedAt} size="md" /></div>}
            {live && next.status === 'confirmed' && (
              <p className="mt-3 font-semibold text-emerald-800">
                {live.queue_position === 0 ? t('live.you_are_next') : t('live.ahead_of_you', { n: num(live.queue_position, lang) })}
              </p>
            )}
          </Link>
        ) : (
          <p className="text-slate-600">{t('home.no_next_turn')}</p>
        )}
        <div className="mt-4 flex flex-wrap gap-2">
          <Link to="/f/book" className={`${linkBtn} bg-emerald-700 text-white`}>{t('book.title')}</Link>
          <Link to="/f/ledger" className={`${linkBtn} border border-slate-300 text-slate-800`}>{t('nav.ledger')}</Link>
        </div>
      </Card>

      {bills.length > 0 && (
        <Card title={t('home.bills_to_answer', { n: num(bills.length, lang) })} className="border-amber-200">
          <ul className="divide-y divide-slate-100">{bills.map((b) => <BillToAnswer key={b.id} bill={b} />)}</ul>
        </Card>
      )}

      {ledger.length > 0 && (
        <Card title={t('home.balances')}>
          <ul className="divide-y divide-slate-100">
            {ledger.map((r) => (
              <li key={r.pump.id} className="flex items-center justify-between gap-2 py-2">
                <span>{r.pump.name}</span>
                <span className={`font-semibold ${r.balance_taka > 0 ? 'text-red-700' : 'text-emerald-700'}`}>
                  {r.balance_taka > 0 ? taka(r.balance_taka, lang) : t('ledger.settled')}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  )
}

import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { ownerDashboard } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import { useAuth } from '../../auth/AuthContext.tsx'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import StatCard from '../../components/StatCard.tsx'
import TurnTimer from '../../components/TurnTimer.tsx'
import Card from '../../components/ui/Card.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { num, taka, timeOf } from '../../i18n/format.ts'

const POLL_MS = Number(import.meta.env.VITE_POLL_MS ?? 5000)

/** Plan status banner (MASTER_PROMPT 6.6). Exported for reuse. */
export function PlanBanner({ status }: { status: string }) {
  const { t } = useTranslation()
  if (status === 'REGISTERED') return null
  return (
    <Link to="/o/subscription" className="block rounded-xl border border-amber-300 bg-amber-50 p-4 text-amber-950 hover:bg-amber-100">
      <p className="font-semibold">{status === 'PENDING' ? t('plan.pending_title') : t('plan.inactive_title')}</p>
      <p className="text-sm">{t('plan.inactive_body')}</p>
    </Link>
  )
}

export default function OwnerHome() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { user } = useAuth()
  const dash = useQuery({
    queryKey: ['dashboard', 'owner'],
    queryFn: ownerDashboard,
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
  })
  if (dash.isPending) return <SkeletonList />
  if (dash.isError) return <p className="text-red-700">{errorMessage(t, dash.error)}</p>
  const d = dash.data
  const runningBooking = d.running ? d.today.find((b) => b.id === d.running!.booking_id) : undefined

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('home.welcome', { name: user?.name })}</h1>
      <PlanBanner status={d.subscription.status} />

      {d.running && (
        <Link to={`/o/turn/${d.running.booking_id}`} className="block rounded-xl border border-blue-300 bg-white p-4 shadow-sm hover:border-blue-500">
          <p className="mb-2 font-semibold text-blue-800">
            {t('home.running_turn')}{runningBooking ? ` · ${runningBooking.farmer.name}` : ''}
          </p>
          <TurnTimer live={d.running} fetchedAt={dash.dataUpdatedAt} size="md" />
        </Link>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
        <StatCard label={t('home.requests')} value={num(d.requests_count, lang)} to="/o/inbox" alert={d.requests_count > 0} />
        <StatCard label={t('home.disputes')} value={num(d.disputes_count, lang)} to="/o/bills" alert={d.disputes_count > 0} />
        <StatCard label={t('home.pending_bills')} value={num(d.pending_bills_count, lang)} to="/o/bills" />
        <StatCard label={t('home.dues_total')} value={taka(d.dues_total_taka, lang)} to="/o/dues" />
        <StatCard label={t('home.claims')} value={num(d.claimed_payments_count, lang)} to="/o/payments" alert={d.claimed_payments_count > 0} />
      </div>

      <Card title={t('today.title')} action={<Link to="/o/today" className="inline-flex min-h-11 items-center font-semibold text-emerald-700">{t('home.open_today')} →</Link>}>
        {d.today.length === 0 ? (
          <p className="text-slate-600">{t('today.empty')}</p>
        ) : (
          <ol className="relative space-y-3 border-l-2 border-slate-200 pl-4">
            {d.today.map((b) => (
              <li key={b.id} className="relative">
                <span className="absolute top-2 -left-[1.4rem] h-3 w-3 rounded-full border-2 border-white bg-emerald-600" aria-hidden="true" />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p><span className="font-mono font-semibold">{timeOf(b.slot_start, lang)}</span> · {b.farmer.name}</p>
                  <BookingStatusBadge status={b.status} />
                </div>
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  )
}

import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { adminStats } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import StatCard from '../../components/StatCard.tsx'
import Card from '../../components/ui/Card.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { num } from '../../i18n/format.ts'

export default function AdminDashboard() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const stats = useQuery({ queryKey: ['admin', 'stats'], queryFn: adminStats })
  if (stats.isPending) return <SkeletonList />
  if (stats.isError) return <p className="text-red-700">{errorMessage(t, stats.error)}</p>
  const s = stats.data
  const n = (v: number) => num(v, lang)

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.dashboard')}</h1>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label={t('role.farmer')} value={n(s.users.farmer)} to="/admin/users" />
        <StatCard label={t('role.owner')} value={n(s.users.owner)} to="/admin/users" />
        <StatCard label={t('nav.pumps')} value={n(s.pumps)} to="/admin/pumps" />
        <StatCard label={t('admin.bookings_today')} value={n(s.bookings_today)} />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <Card title={t('nav.bills')}>
          <dl className="grid grid-cols-[1fr_auto] gap-y-1">
            {Object.entries(s.bills_by_status).map(([k, v]) => (
              <div key={k} className="contents"><dt className="text-slate-600">{t(`status.bill.${k}`)}</dt><dd className="font-semibold">{n(v)}</dd></div>
            ))}
          </dl>
        </Card>
        <Card title={t('nav.sms')}>
          <dl className="grid grid-cols-[1fr_auto] gap-y-1">
            <dt className="text-slate-600">{t('sms.status.sent')}</dt><dd className="font-semibold">{n(s.sms.sent)}</dd>
            <dt className="text-slate-600">{t('sms.status.failed')}</dt>
            <dd className={`font-semibold ${s.sms.failed ? 'text-red-700' : ''}`}>{n(s.sms.failed)}</dd>
            <dt className="text-slate-600">{t('sms.status.received')}</dt><dd className="font-semibold">{n(s.sms.received)}</dd>
          </dl>
        </Card>
        <Card title={t('nav.subscription')}>
          <dl className="grid grid-cols-[1fr_auto] gap-y-1">
            {Object.entries(s.subscriptions).map(([k, v]) => (
              <div key={k} className="contents"><dt className="text-slate-600">{t(`plan.status.${k}`)}</dt><dd className="font-semibold">{n(v)}</dd></div>
            ))}
            <dt className="text-slate-600">{t('admin.applink_base')}</dt>
            <dd className="font-semibold">{s.applink_base_size === null ? '—' : n(s.applink_base_size)}</dd>
          </dl>
        </Card>
      </div>
      <a href={`${import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'}/admin/`} target="_blank" rel="noreferrer"
         className="inline-flex min-h-11 items-center font-semibold text-emerald-700">{t('home.django_admin')} ↗</a>
    </div>
  )
}

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { adminPumps } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import { localPhone } from '../../auth/phone.ts'
import Badge from '../../components/ui/Badge.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Pager from '../../components/ui/Pager.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { num, taka, timeRange } from '../../i18n/format.ts'

export default function AdminPumps() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [page, setPage] = useState(1)
  const pumps = useQuery({ queryKey: ['admin', 'pumps', page], queryFn: () => adminPumps(page), placeholderData: keepPreviousData })
  const list = pumps.data?.results ?? []
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.pumps')}</h1>
      {pumps.isPending && <Spinner />}
      {pumps.isError && <p className="text-red-700">{errorMessage(t, pumps.error)}</p>}
      {pumps.data && list.length === 0 && <EmptyState title={t('admin.no_pumps')} />}
      <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {list.map((p) => (
          <li key={p.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{p.name}</p>
              <div className="flex gap-1">
                {!p.is_active && <Badge tone="slate">{t('admin.inactive')}</Badge>}
                <Badge tone={p.plan_active ? 'green' : 'amber'}>{p.plan_active ? t('admin.plan_on') : t('admin.plan_off')}</Badge>
              </div>
            </div>
            <p className="text-sm text-slate-600">{p.village}, {p.upazila}{p.district ? `, ${p.district}` : ''}</p>
            <p className="text-sm">{p.owner.name} · <span className="font-mono">{localPhone(p.owner.phone)}</span></p>
            <p className="text-sm text-slate-600">
              {t('pump.per_hour', { amount: taka(p.hourly_rate, lang) })} · {timeRange(p.open_time, p.close_time, lang)} · {t('pump.slot_count', { n: num(p.slot_count, lang) })}
            </p>
          </li>
        ))}
      </ul>
      {pumps.data && <Pager page={page} count={pumps.data.count} onPage={setPage} />}
    </div>
  )
}

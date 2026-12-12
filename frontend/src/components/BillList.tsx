import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { listBills } from '../api/endpoints.ts'
import { errorMessage } from '../api/errors.ts'
import { date as fmtDate, num, taka } from '../i18n/format.ts'
import { BillStatusBadge } from './BillCard.tsx'
import EmptyState from './ui/EmptyState.tsx'
import SkeletonList from './ui/Skeleton.tsx'

export interface BillTab {
  key: string
  status?: string
}

/** Bills list with status tabs; rows link to `${base}/${id}`. Shows the farmer name for owners. */
export default function BillList({ tabs, base, showFarmer }: { tabs: BillTab[]; base: string; showFarmer?: boolean }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [tab, setTab] = useState(tabs[0].key)
  const current = tabs.find((x) => x.key === tab) ?? tabs[0]
  const bills = useQuery({ queryKey: ['bills', 'list', current.status ?? 'all'], queryFn: () => listBills({ status: current.status }) })
  const list = bills.data?.results ?? []
  return (
    <div className="space-y-4">
      <div role="tablist" className="flex gap-1 overflow-x-auto rounded-xl bg-slate-100 p-1">
        {tabs.map((x) => (
          <button key={x.key} role="tab" type="button" aria-selected={tab === x.key} onClick={() => setTab(x.key)}
                  className={`min-h-11 flex-1 shrink-0 rounded-lg px-3 font-semibold whitespace-nowrap ${
                    tab === x.key ? 'bg-white text-emerald-800 shadow-sm' : 'text-slate-600'}`}>
            {t(`bills.tab.${x.key}`)}
          </button>
        ))}
      </div>
      {bills.isPending && <SkeletonList />}
      {bills.isError && <p className="text-red-700">{errorMessage(t, bills.error)}</p>}
      {bills.data && list.length === 0 && <EmptyState title={t('bills.empty')} />}
      <ul className="space-y-3">
        {list.map((b) => (
          <li key={b.id}>
            <Link to={`${base}/${b.id}`} className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-emerald-300">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold">{t('bill.title', { code: b.code })} · {fmtDate(b.date, lang)}</p>
                <BillStatusBadge status={b.status} />
              </div>
              <p className="mt-1 text-slate-700">
                {showFarmer && <span className="font-medium">{b.farmer.name} · </span>}
                {t('bill.formula', { minutes: num(b.billed_minutes, lang), rate: taka(b.rate, lang), amount: taka(b.amount_taka, lang) })}
              </p>
              <p className="text-sm text-slate-500">{b.pump.name}{b.is_paid ? ` · ✓ ${t('bill.paid')}` : ''}</p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

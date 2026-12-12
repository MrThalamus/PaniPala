import { useMutation, useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { getDues, remindDues } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { LedgerRow } from '../../api/types.ts'
import { localPhone } from '../../auth/phone.ts'
import Button from '../../components/ui/Button.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { date as fmtDate, digits, taka } from '../../i18n/format.ts'

function DueRow({ row }: { row: LedgerRow }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const remind = useMutation({ mutationFn: () => remindDues(row.pump.id, row.farmer.id) })
  const payHref = `/o/payments?pump=${row.pump.id}&farmer=${row.farmer.id}${row.balance_taka > 0 ? `&amount=${row.balance_taka}` : ''}`
  return (
    <li className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-lg font-semibold">{row.farmer.name}</p>
          <a href={`tel:+${row.farmer.phone}`} className="inline-flex min-h-11 items-center font-mono text-emerald-700">
            {digits(localPhone(row.farmer.phone), lang)}
          </a>
          <p className="text-sm text-slate-500">{row.pump.name}</p>
        </div>
        <div className="text-right">
          <p className={`text-2xl font-bold ${row.balance_taka > 0 ? 'text-red-700' : 'text-slate-700'}`}>{taka(row.balance_taka, lang)}</p>
          <p className="text-sm text-slate-500">{t('ledger.balance_due')}</p>
        </div>
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-2 text-sm sm:grid-cols-3">
        <div><dt className="text-slate-500">{t('ledger.pending')}</dt><dd>{taka(row.pending_taka, lang)}</dd></div>
        <div><dt className="text-slate-500">{t('ledger.disputed')}</dt><dd>{taka(row.disputed_taka, lang)}</dd></div>
        <div className="col-span-2 sm:col-span-1">
          <dt className="text-slate-500">{t('dues.oldest')}</dt>
          <dd>{row.oldest_unpaid_date ? fmtDate(row.oldest_unpaid_date, lang) : '—'}</dd>
        </div>
      </dl>
      {remind.isSuccess && <p className="mt-2 text-sm text-emerald-700" aria-live="polite">{t('dues.reminded')}</p>}
      {remind.isError && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage(t, remind.error)}</p>}
      <div className="mt-3 flex flex-col gap-2 sm:flex-row">
        <Link to={payHref} className="inline-flex min-h-11 items-center justify-center rounded-lg bg-emerald-700 px-4 font-semibold text-white">
          {t('dues.record_payment')}
        </Link>
        {row.balance_taka > 0 && (
          <Button variant="secondary" onClick={() => remind.mutate()} disabled={remind.isPending || remind.isSuccess}>
            {t('dues.remind')}
          </Button>
        )}
      </div>
    </li>
  )
}

export default function Dues() {
  const { t, i18n } = useTranslation()
  const dues = useQuery({ queryKey: ['ledger', 'dues'], queryFn: () => getDues() })
  if (dues.isPending) return <Spinner />
  if (dues.isError) return <p className="text-red-700">{errorMessage(t, dues.error)}</p>
  const rows = dues.data.results
  const total = rows.reduce((s, r) => s + Math.max(0, r.balance_taka), 0)
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h1 className="text-2xl font-bold text-emerald-800">{t('dues.title')}</h1>
        {rows.length > 0 && <p className="text-slate-700">{t('dues.total', { amount: taka(total, i18n.language) })}</p>}
      </div>
      <p className="text-slate-600">{t('dues.intro')}</p>
      {rows.length === 0 ? <EmptyState title={t('dues.empty')} /> : (
        <ul className="grid gap-3 lg:grid-cols-2">{rows.map((r) => <DueRow key={`${r.pump.id}-${r.farmer.id}`} row={r} />)}</ul>
      )}
    </div>
  )
}

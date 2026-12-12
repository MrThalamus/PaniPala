import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import type { Bill, BillStatus } from '../api/types.ts'
import { duration, num, taka } from '../i18n/format.ts'
import Badge, { type BadgeTone } from './ui/Badge.tsx'

const TONE: Record<BillStatus, BadgeTone> = {
  pending: 'amber', accepted: 'green', auto_accepted: 'green', adjusted: 'green', disputed: 'red', kept: 'red',
}

export function BillStatusBadge({ status }: { status: BillStatus }) {
  const { t } = useTranslation()
  return <Badge tone={TONE[status]}>{t(`status.bill.${status}`)}</Badge>
}

/** Bill summary: billed minutes x rate = amount (R1, R2), paused time shown as not billed. */
export default function BillCard({ bill, href }: { bill: Bill; href?: string }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  return (
    <section className="rounded-xl border border-emerald-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">{t('bill.title', { code: bill.code })}</h3>
        <BillStatusBadge status={bill.status} />
      </div>
      <p className="mt-3 text-2xl font-bold text-emerald-800">{taka(bill.amount_taka, lang)}</p>
      <p className="text-slate-700">
        {t('bill.formula', { minutes: num(bill.billed_minutes, lang), rate: taka(bill.rate, lang), amount: taka(bill.amount_taka, lang) })}
      </p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-slate-500">{t('bill.run_time')}</dt><dd>{duration(bill.run_seconds, lang)}</dd>
        <dt className="text-slate-500">{t('bill.paused_time')}</dt><dd>{duration(bill.paused_seconds, lang)} ({t('bill.not_billed')})</dd>
      </dl>
      {bill.clock_flag && <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{t('bill.clock_flag')}</p>}
      {href && (
        <Link to={href} className="mt-3 inline-flex min-h-11 items-center font-semibold text-emerald-700">{t('bill.open')} →</Link>
      )}
    </section>
  )
}

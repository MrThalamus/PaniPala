import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { getAgreement } from '../api/endpoints.ts'
import type { Bill } from '../api/types.ts'
import { date as fmtDate, digits, taka } from '../i18n/format.ts'
import { useAreaText } from '../lib/area.ts'
import { BillStatusBadge } from './BillCard.tsx'

/** Season installment bill (docs/BIGHA_MODE.md 6): plot, area, rate per bigha, season total, this installment,
 * due date and the other installments of the same season plan. */
export default function SeasonBillBreakdown({ bill, billBase }: { bill: Bill; billBase: string }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const areaText = useAreaText()
  const agreement = useQuery({
    queryKey: ['agreements', bill.agreement_id],
    queryFn: () => getAgreement(bill.agreement_id!),
    enabled: bill.agreement_id !== null,
  })
  const a = agreement.data
  const k = digits(String(bill.installment_no ?? 1), lang)
  const n = digits(String(bill.installment_count ?? 1), lang)
  const changed = a && a.area_decimal !== a.original_area_decimal

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">{t('bill.title', { code: bill.code })}</h1>
          <p className="text-slate-600">{bill.pump.name} · {t('season.installment', { k, n })}</p>
          <p className="text-sm text-slate-500">{bill.farmer.name}</p>
        </div>
        <BillStatusBadge status={bill.status} />
      </div>

      <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
        {a && <><dt className="text-slate-500">{t('season.plot')}</dt><dd>{a.plot.name}</dd></>}
        <dt className="text-slate-500">{t('season.area')}</dt><dd>{areaText(bill.area_decimal ?? 0)}</dd>
        <dt className="text-slate-500">{t('season.rate')}</dt><dd>{taka(bill.rate, lang)}</dd>
        <dt className="text-slate-500">{t('season.total')}</dt><dd>{taka(bill.season_total_taka ?? 0, lang)}</dd>
        {bill.due_date && <><dt className="text-slate-500">{t('season.due')}</dt><dd>{fmtDate(bill.due_date, lang)}</dd></>}
      </dl>

      <div className="mt-4 rounded-lg bg-emerald-50 p-3">
        <p className="text-slate-700">
          {t('season.formula', { area: areaText(bill.area_decimal ?? 0), rate: taka(bill.rate, lang),
                                 total: taka(bill.season_total_taka ?? 0, lang) })}
        </p>
        <p className="mt-1 text-sm text-slate-600">{t('season.this_installment')} ({k}/{n})</p>
        <p className="text-3xl font-bold text-emerald-800">{taka(bill.amount_taka, lang)}</p>
        {changed && (
          <p className="mt-1 text-sm text-slate-600">
            {t('season.was', { area: areaText(a.original_area_decimal), total: taka(a.original_total_taka, lang) })}
          </p>
        )}
        {bill.is_paid && <p className="mt-1 font-semibold text-emerald-800">✓ {t('bill.paid')}</p>}
      </div>

      {bill.claimed_area_decimal !== null && (
        <p className="mt-3 text-sm text-slate-700">
          {t('season.claimed', { area: areaText(bill.claimed_area_decimal), reason: bill.dispute_reason })}
        </p>
      )}
      {bill.owner_note && <p className="mt-1 text-sm text-slate-700">{t('bill.owner_note', { note: bill.owner_note })}</p>}

      {a && a.bills.length > 1 && (
        <div className="mt-4">
          <h2 className="font-semibold">{t('season.installments')}</h2>
          <ul className="mt-1 divide-y divide-slate-100">
            {a.bills.map((x) => (
              <li key={x.id}>
                <Link to={`${billBase}/${x.id}`}
                      className={`flex min-h-11 items-center justify-between gap-2 py-2 ${x.id === bill.id ? 'font-semibold' : ''}`}>
                  <span>{digits(`${x.installment_no}/${x.installment_count}`, lang)} · {taka(x.amount_taka, lang)}</span>
                  <BillStatusBadge status={x.status} />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      <details className="mt-4 text-sm text-slate-700">
        <summary className="min-h-11 cursor-pointer py-2 font-semibold text-emerald-700">{t('rules.bigha_title')}</summary>
        <ul className="list-disc space-y-1 pl-5">
          {['r14', 'r15', 'r16', 'r17'].map((r) => <li key={r}>{t(`rules.${r}`)}</li>)}
        </ul>
        <Link to="/rules" className="mt-2 inline-flex min-h-11 items-center font-semibold text-emerald-700">
          {t('rules.all_rules')} →
        </Link>
      </details>
    </section>
  )
}

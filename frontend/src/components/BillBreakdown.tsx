import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import type { Bill } from '../api/types.ts'
import { date as fmtDate, digits, duration, num, taka, timeOf } from '../i18n/format.ts'
import { computeBill } from '../lib/billing.ts'
import { BillStatusBadge } from './BillCard.tsx'

const iso = (d: Date) => d.toISOString()

/** The bill table (proposal page 8): pump, date/slot, run intervals, pauses with reasons, minutes × rate = amount. */
export default function BillBreakdown({ bill }: { bill: Bill }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  let runs: [Date, Date][] = []
  let pauses: [Date, Date, string][] = []
  try {
    const calc = computeBill(bill.events.map((e) => ({ type: e.type, at: e.effective_time, reason: e.reason })), bill.rate)
    runs = calc.runs
    pauses = calc.pauses
  } catch {
    // events incomplete (should not happen for a bill): show totals only
  }
  const secsBetween = (a: Date, b: Date) => (b.getTime() - a.getTime()) / 1000
  const adjusted = bill.billed_minutes !== bill.original_minutes

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">{t('bill.title', { code: bill.code })}</h1>
          <p className="text-slate-600">
            {bill.pump.name} · {fmtDate(bill.date, lang)} · {t('booking.slot')} {digits(String(bill.slot_no), lang)}
          </p>
          <p className="text-sm text-slate-500">{bill.farmer.name}</p>
        </div>
        <BillStatusBadge status={bill.status} />
      </div>

      <table className="mt-4 w-full text-sm">
        <caption className="sr-only">{t('bill.breakdown')}</caption>
        <tbody className="divide-y divide-slate-100">
          {runs.map(([a, b], i) => (
            <tr key={`r${i}`}>
              <th scope="row" className="py-2 pr-2 text-left font-normal text-slate-600">{t('bill.run_n', { n: digits(String(i + 1), lang) })}</th>
              <td className="py-2 font-mono whitespace-nowrap">{timeOf(iso(a), lang)}⁠–⁠{timeOf(iso(b), lang)}</td>
              <td className="py-2 text-right">{duration(secsBetween(a, b), lang)}</td>
            </tr>
          ))}
          {pauses.map(([a, b, reason], i) => (
            <tr key={`p${i}`} className="text-orange-800">
              <th scope="row" className="py-2 pr-2 text-left font-normal">{t('bill.pause_n', { reason: t(`reason.${reason || 'other'}`) })}</th>
              <td className="py-2 font-mono whitespace-nowrap">{timeOf(iso(a), lang)}⁠–⁠{timeOf(iso(b), lang)}</td>
              <td className="py-2 text-right">{duration(secsBetween(a, b), lang)} · {t('bill.not_billed')}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mt-4 rounded-lg bg-emerald-50 p-3">
        <p className="text-slate-700">
          {t('bill.formula', { minutes: num(bill.billed_minutes, lang), rate: taka(bill.rate, lang), amount: taka(bill.amount_taka, lang) })}
        </p>
        <p className="mt-1 text-3xl font-bold text-emerald-800">{taka(bill.amount_taka, lang)}</p>
        {adjusted && (
          <p className="mt-1 text-sm text-slate-600">
            {t('bill.was', { minutes: num(bill.original_minutes, lang), amount: taka(bill.original_amount_taka, lang) })}
          </p>
        )}
        {bill.is_paid && <p className="mt-1 font-semibold text-emerald-800">✓ {t('bill.paid')}</p>}
      </div>

      {bill.clock_flag && <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{t('bill.clock_flag')}</p>}
      {bill.claimed_minutes !== null && (
        <p className="mt-3 text-sm text-slate-700">
          {t('bill.claimed', { minutes: num(bill.claimed_minutes, lang), reason: bill.dispute_reason })}
        </p>
      )}
      {bill.owner_note && <p className="mt-1 text-sm text-slate-700">{t('bill.owner_note', { note: bill.owner_note })}</p>}

      <details className="mt-4 text-sm text-slate-700">
        <summary className="min-h-11 cursor-pointer py-2 font-semibold text-emerald-700">{t('rules.title')}</summary>
        <ul className="list-disc space-y-1 pl-5">
          {['r1', 'r2', 'r3', 'r4', 'r5', 'r7', 'r8'].map((k) => <li key={k}>{t(`rules.${k}`)}</li>)}
        </ul>
        <Link to="/rules" className="mt-2 inline-flex min-h-11 items-center font-semibold text-emerald-700">
          {t('rules.all_rules')} →
        </Link>
      </details>
    </section>
  )
}

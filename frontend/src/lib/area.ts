import { useTranslation } from 'react-i18next'
import type { Bill, Pump } from '../api/types.ts'
import { digits, num, taka } from '../i18n/format.ts'
import { BIGHA_DECIMALS } from './billing.ts'

/** decimal -> bigha, two decimals (66 -> 2, 50 -> 1.52). */
export const toBigha = (decimal: number) => Math.round((decimal / BIGHA_DECIMALS) * 100) / 100

/** "2 bigha (66 decimal)" / "২ বিঘা (৬৬ শতাংশ)". */
export function useAreaText() {
  const { t, i18n } = useTranslation()
  return (decimal: number) =>
    t('plot.area_both', { bigha: num(toBigha(decimal), i18n.language), decimal: num(decimal, i18n.language) })
}

/** A pump's price: "৳100/hour" or "৳1500/bigha · season" (docs/BIGHA_MODE.md 6). */
export function useRateLabel() {
  const { t, i18n } = useTranslation()
  return (p: Pick<Pump, 'billing_mode' | 'bigha_rate' | 'hourly_rate'>) => p.billing_mode === 'per_bigha' && p.bigha_rate
    ? t('billing.per_bigha', { rate: taka(p.bigha_rate, i18n.language) })
    : t('billing.per_hour', { rate: taka(p.hourly_rate, i18n.language) })
}

/** One-line summary of a bill: "90 min × ৳100/hour = ৳150" or "Season installment 1/2 · 99 decimal × …". */
export function useBillSummary() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const areaText = useAreaText()
  return (b: Bill) => {
    if (b.kind !== 'season') {
      return t('bill.formula', { minutes: num(b.billed_minutes, lang), rate: taka(b.rate, lang), amount: taka(b.amount_taka, lang) })
    }
    const label = t('season.installment', { k: digits(String(b.installment_no ?? 1), lang), n: digits(String(b.installment_count ?? 1), lang) })
    const formula = t('season.formula', { area: areaText(b.area_decimal ?? 0), rate: taka(b.rate, lang),
                                          total: taka(b.season_total_taka ?? 0, lang) })
    return `${label} · ${formula}`
  }
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { getBill, resolveBill } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { Bill } from '../../api/types.ts'
import BillBreakdown from '../../components/BillBreakdown.tsx'
import EventLog from '../../components/EventLog.tsx'
import SeasonBillBreakdown from '../../components/SeasonBillBreakdown.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import { controlCls } from '../../components/ui/Input.tsx'
import { num, taka } from '../../i18n/format.ts'
import Spinner from '../../components/ui/Spinner.tsx'
import { useAreaText } from '../../lib/area.ts'
import { amountFor, seasonTotal } from '../../lib/billing.ts'

function DisputePanel({ bill }: { bill: Bill }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const qc = useQueryClient()
  const [note, setNote] = useState('')
  const resolve = useMutation({
    mutationFn: (action: 'adjust' | 'keep') => resolveBill(bill.id, action, note.trim()),
    onSuccess: (b) => {
      qc.setQueryData(['bills', b.id], b)
      qc.invalidateQueries({ queryKey: ['bills'] })
      qc.invalidateQueries({ queryKey: ['agreements'] })
      qc.invalidateQueries({ queryKey: ['ledger'] })
    },
  })
  const errs = fieldErrors(t, resolve.error)
  const claimed = bill.claimed_minutes ?? 0
  const areaText = useAreaText()
  const season = bill.kind === 'season'
  const claimedArea = bill.claimed_area_decimal ?? 0
  const newTotal = season && claimedArea >= 1 ? seasonTotal(claimedArea, bill.rate) : 0
  return (
    <Card title={t('bill.dispute_panel')} className="border-red-200">
      {season ? (
        <div className="grid grid-cols-2 gap-3 text-center">
          <div className="rounded-lg bg-slate-50 p-3">
            <p className="text-sm text-slate-500">{t('season.billed_area')}</p>
            <p className="text-lg font-bold">{areaText(bill.area_decimal ?? 0)}</p>
            <p className="text-slate-700">{taka(bill.season_total_taka ?? 0, lang)}</p>
          </div>
          <div className="rounded-lg bg-red-50 p-3">
            <p className="text-sm text-red-700">{t('bill.farmer_claims')}</p>
            <p className="text-lg font-bold text-red-800">{areaText(claimedArea)}</p>
            <p className="text-red-800">{taka(newTotal, lang)}</p>
          </div>
        </div>
      ) : (
      <div className="grid grid-cols-2 gap-3 text-center">
        <div className="rounded-lg bg-slate-50 p-3">
          <p className="text-sm text-slate-500">{t('bill.billed')}</p>
          <p className="text-xl font-bold">{t('bill.minutes', { n: num(bill.billed_minutes, lang) })}</p>
          <p className="text-slate-700">{taka(bill.amount_taka, lang)}</p>
        </div>
        <div className="rounded-lg bg-red-50 p-3">
          <p className="text-sm text-red-700">{t('bill.farmer_claims')}</p>
          <p className="text-xl font-bold text-red-800">{t('bill.minutes', { n: num(claimed, lang) })}</p>
          <p className="text-red-800">{taka(amountFor(claimed, bill.rate), lang)}</p>
        </div>
      </div>
      )}
      {bill.dispute_reason && <p className="mt-3 text-slate-700">“{bill.dispute_reason}”</p>}
      <label className="mt-4 block">
        <span className="mb-1 block text-sm font-medium text-slate-700">{t('bill.owner_note_label')}</span>
        <textarea className={`${controlCls} min-h-20 py-2`} maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
        {errs.note && <span className="mt-1 block text-sm text-red-700">{errs.note}</span>}
      </label>
      {resolve.isError && !Object.keys(errs).length && <p role="alert" className="mt-2 text-red-700">{errorMessage(t, resolve.error)}</p>}
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <Button onClick={() => resolve.mutate('adjust')} disabled={resolve.isPending}>
          {season
            ? t('season.adjust', { area: areaText(claimedArea), total: taka(newTotal, lang) })
            : t('bill.adjust', { amount: taka(amountFor(claimed, bill.rate), lang) })}
        </Button>
        <Button variant="secondary" onClick={() => resolve.mutate('keep')} disabled={resolve.isPending || !note.trim()}>
          {t('bill.keep')}
        </Button>
      </div>
      <p className="mt-2 text-sm text-slate-500">{t('bill.keep_hint')}</p>
    </Card>
  )
}

export default function OwnerBillDetail() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const bill = useQuery({ queryKey: ['bills', id], queryFn: () => getBill(id) })
  if (bill.isPending) return <Spinner />
  if (bill.isError) return <p className="text-red-700">{errorMessage(t, bill.error)}</p>
  return (
    <div className="space-y-4">
      <Link to="/o/bills" className="inline-flex min-h-11 items-center text-emerald-700">← {t('nav.bills')}</Link>
      {bill.data.kind === 'season' ? <SeasonBillBreakdown bill={bill.data} billBase="/o/bills" /> : <BillBreakdown bill={bill.data} />}
      {bill.data.status === 'disputed' && <DisputePanel bill={bill.data} />}
      {bill.data.kind !== 'season' && <Card title={t('live.events')}><EventLog events={bill.data.events} /></Card>}
    </div>
  )
}

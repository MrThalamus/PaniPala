import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { acceptBill, disputeBill, disputeSeasonBill, getBill } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { Bill } from '../../api/types.ts'
import BillBreakdown from '../../components/BillBreakdown.tsx'
import EventLog from '../../components/EventLog.tsx'
import SeasonBillBreakdown from '../../components/SeasonBillBreakdown.tsx'
import Segmented from '../../components/ui/Segmented.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import Input, { controlCls } from '../../components/ui/Input.tsx'
import Modal from '../../components/ui/Modal.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { dateTime, num, taka } from '../../i18n/format.ts'
import { useAreaText } from '../../lib/area.ts'
import { amountFor, BIGHA_DECIMALS, seasonTotal } from '../../lib/billing.ts'
import { runOrQueue, type QueuedOr } from '../../offline/outbox.ts'

function hoursLeft(iso: string): number {
  return Math.max(0, Math.ceil((new Date(iso).getTime() - Date.now()) / 3_600_000))
}

function Actions({ bill }: { bill: Bill }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const qc = useQueryClient()
  const [disputing, setDisputing] = useState(false)
  const [claimed, setClaimed] = useState('')
  const [unit, setUnit] = useState<'bigha' | 'decimal'>('decimal')
  const [reason, setReason] = useState('')
  const areaText = useAreaText()
  const season = bill.kind === 'season'
  const billedArea = bill.area_decimal ?? 0
  const [queuedAs, setQueuedAs] = useState<'accept' | 'dispute' | null>(null)
  const done = (res: QueuedOr<Bill>, action: 'accept' | 'dispute') => {
    if (res.queued) {
      setQueuedAs(action) // offline: saved in the outbox, synced later
      return
    }
    qc.setQueryData(['bills', res.data.id], res.data)
    qc.invalidateQueries({ queryKey: ['bills'] })
    qc.invalidateQueries({ queryKey: ['ledger'] })
  }
  const accept = useMutation({
    mutationFn: () => runOrQueue('bill_accept', { bill_id: bill.id }, () => acceptBill(bill.id)),
    onSuccess: (res) => done(res, 'accept'),
  })
  // Season bills (R17): the claim is a plot size, entered in bigha or decimal and sent in decimal.
  const claimedArea = unit === 'bigha' ? Math.round(Number(claimed) * BIGHA_DECIMALS) : Math.round(Number(claimed))
  const dispute = useMutation({
    mutationFn: () => season
      ? runOrQueue('bill_dispute', { bill_id: bill.id, claimed_area_decimal: claimedArea, reason: reason.trim() },
        () => disputeSeasonBill(bill.id, claimedArea, reason.trim()))
      : runOrQueue('bill_dispute', { bill_id: bill.id, claimed_minutes: Number(claimed), reason: reason.trim() },
        () => disputeBill(bill.id, Number(claimed), reason.trim())),
    onSuccess: (res) => {
      done(res, 'dispute')
      setDisputing(false)
    },
  })
  const errs = fieldErrors(t, dispute.error)
  const claimedNum = Number(claimed)
  const claimedOk = season
    ? claimed !== '' && Number.isFinite(claimedNum) && claimedArea >= 1 && claimedArea < billedArea
    : claimed !== '' && Number.isInteger(claimedNum) && claimedNum >= 0 && claimedNum < bill.billed_minutes

  if (queuedAs) {
    return (
      <Card>
        <p className="text-slate-800" aria-live="polite">
          {t(queuedAs === 'accept' ? 'offline.bill_accept_queued' : 'offline.bill_dispute_queued')}
        </p>
      </Card>
    )
  }
  if (bill.status === 'disputed') {
    return <Card><p className="text-slate-700">{t('bill.waiting_owner')}</p></Card>
  }
  if (bill.status !== 'pending' && bill.status !== 'kept') return null

  return (
    <Card>
      {bill.status === 'pending' && bill.auto_accept_at && (
        <p className="mb-3 text-slate-700">
          {t('bill.auto_accept_in', { hours: num(hoursLeft(bill.auto_accept_at), lang), at: dateTime(bill.auto_accept_at, lang) })}
        </p>
      )}
      {bill.status === 'kept' && <p className="mb-3 text-slate-700">{t('bill.kept_hint')}</p>}
      {accept.isError && <p role="alert" className="mb-3 text-red-700">{errorMessage(t, accept.error)}</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        <Button className="min-h-12 text-lg" onClick={() => accept.mutate()} disabled={accept.isPending}>
          ✓ {t('bill.accept')}
        </Button>
        {bill.status === 'pending' && (
          <Button variant="danger" className="min-h-12 text-lg" onClick={() => setDisputing(true)}>{t('bill.dispute')}</Button>
        )}
      </div>

      <Modal open={disputing} title={t('bill.dispute_title')} onClose={() => setDisputing(false)}
             footer={<>
               <Button variant="secondary" onClick={() => setDisputing(false)}>{t('common.cancel')}</Button>
               <Button variant="danger" disabled={!claimedOk || !reason.trim() || dispute.isPending}
                       onClick={() => dispute.mutate()}>{t('bill.dispute_send')}</Button>
             </>}>
        {season ? (
          <>
            <p className="mb-3 text-slate-600">{t('season.dispute_body', { area: areaText(billedArea) })}</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Segmented label={t('plot.unit')} value={unit} onChange={(u) => { setUnit(u); setClaimed('') }}
                         options={[{ value: 'bigha', label: t('plot.bigha') }, { value: 'decimal', label: t('plot.decimal') }]} />
              <Input label={t('season.claimed_label')} type="number" inputMode="decimal" min={0}
                     step={unit === 'bigha' ? 0.01 : 1} value={claimed} onChange={(e) => setClaimed(e.target.value)}
                     error={errs.claimed_area_decimal}
                     hint={claimedOk ? `${areaText(claimedArea)} · ${t('season.claimed_total', { total: taka(seasonTotal(claimedArea, bill.rate), lang) })}`
                       : t('plot.bigha_hint')} />
            </div>
          </>
        ) : (
          <>
            <p className="mb-3 text-slate-600">{t('bill.dispute_body', { minutes: num(bill.billed_minutes, lang) })}</p>
            <Input label={t('bill.claimed_label')} type="number" inputMode="numeric" min={0} max={bill.billed_minutes - 1}
                   value={claimed} onChange={(e) => setClaimed(e.target.value)} error={errs.claimed_minutes}
                   hint={claimedOk ? t('bill.claimed_amount', { amount: taka(amountFor(claimedNum, bill.rate), lang) }) : undefined} />
          </>
        )}
        <label className="mt-3 block">
          <span className="mb-1 block text-sm font-medium text-slate-700">{t('bill.reason_label')}</span>
          <textarea className={`${controlCls} min-h-20 py-2`} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />
          {errs.reason && <span className="mt-1 block text-sm text-red-700">{errs.reason}</span>}
        </label>
        {dispute.isError && !Object.keys(errs).length && <p role="alert" className="mt-2 text-red-700">{errorMessage(t, dispute.error)}</p>}
      </Modal>
    </Card>
  )
}

export default function FarmerBillDetail() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const bill = useQuery({ queryKey: ['bills', id], queryFn: () => getBill(id) })
  if (bill.isPending) return <Spinner />
  if (bill.isError) return <p className="text-red-700">{errorMessage(t, bill.error)}</p>
  return (
    <div className="space-y-4">
      <Link to="/f/bills" className="inline-flex min-h-11 items-center text-emerald-700">← {t('nav.bills')}</Link>
      {bill.data.kind === 'season' ? <SeasonBillBreakdown bill={bill.data} billBase="/f/bills" /> : <BillBreakdown bill={bill.data} />}
      <Actions bill={bill.data} />
      {bill.data.kind !== 'season' && <Card title={t('live.events')}><EventLog events={bill.data.events} /></Card>}
    </div>
  )
}

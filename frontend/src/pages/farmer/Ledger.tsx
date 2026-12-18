import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { createPayment, getLedger } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { LedgerEntry, LedgerRow } from '../../api/types.ts'
import { BillStatusBadge } from '../../components/BillCard.tsx'
import PaymentFields, { EMPTY_PAYMENT, type PaymentFieldValues } from '../../components/PaymentFields.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Select from '../../components/ui/Select.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { date as fmtDate, dateTime, num, taka } from '../../i18n/format.ts'
import type { BillStatus } from '../../api/types.ts'

export function SummaryCard({ row }: { row: LedgerRow }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const owes = row.balance_taka > 0
  return (
    <Card title={row.pump.name}>
      <p className={`text-3xl font-bold ${owes ? 'text-red-700' : 'text-emerald-700'}`}>
        {row.balance_taka < 0 ? taka(-row.balance_taka, lang) : taka(row.balance_taka, lang)}
      </p>
      <p className="text-sm text-slate-600">
        {owes ? t('ledger.balance_due') : row.balance_taka < 0 ? t('ledger.advance') : t('ledger.settled')}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div><dt className="text-slate-500">{t('ledger.agreed')}</dt><dd className="font-semibold">{taka(row.agreed_taka, lang)}</dd></div>
        <div><dt className="text-slate-500">{t('ledger.paid')}</dt><dd className="font-semibold">{taka(row.paid_taka, lang)}</dd></div>
        <div><dt className="text-slate-500">{t('ledger.pending')}</dt><dd>{taka(row.pending_taka, lang)}</dd></div>
        <div><dt className="text-slate-500">{t('ledger.disputed')}</dt><dd>{taka(row.disputed_taka, lang)}</dd></div>
        {row.claimed_taka > 0 && (
          <div className="col-span-2"><dt className="text-slate-500">{t('ledger.claimed')}</dt><dd>{taka(row.claimed_taka, lang)}</dd></div>
        )}
      </dl>
      {row.oldest_unpaid_date && (
        <p className="mt-2 text-sm text-slate-600">{t('ledger.oldest_unpaid', { date: fmtDate(row.oldest_unpaid_date, lang) })}</p>
      )}
    </Card>
  )
}

export function EntryList({ entries, billBase }: { entries: LedgerEntry[]; billBase: string }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  if (entries.length === 0) return <p className="text-slate-500">{t('ledger.no_entries')}</p>
  return (
    <ul className="divide-y divide-slate-100">
      {entries.map((e) => {
        const body = (
          <div className="flex items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <p className="font-medium">
                {e.type === 'bill' ? t('bill.title', { code: e.code }) : t('ledger.payment', { method: t(`payment.${e.method}`) })}
                {e.kind === 'season' && (
                  <span className="ml-1 text-sm font-normal text-emerald-800">
                    · {t('season.installment', { k: num(e.installment_no ?? 1, lang), n: num(e.installment_count ?? 1, lang) })}
                  </span>
                )}
              </p>
              <p className="text-sm text-slate-500">{dateTime(e.date, lang)} · {e.pump.name}</p>
            </div>
            <div className="shrink-0 text-right">
              <p className={`font-semibold ${e.type === 'payment' ? 'text-emerald-700' : ''}`}>
                {e.type === 'payment' ? '−' : ''}{taka(e.amount_taka, lang)}
              </p>
              {e.type === 'bill' ? (
                <span className="flex justify-end gap-1">
                  <BillStatusBadge status={e.status as BillStatus} />
                  {e.is_paid && <Badge tone="green">{t('bill.paid')}</Badge>}
                </span>
              ) : (
                <Badge tone={e.status === 'confirmed' ? 'green' : e.status === 'rejected' ? 'red' : 'amber'}>
                  {t(`status.payment.${e.status}`)}
                </Badge>
              )}
            </div>
          </div>
        )
        return (
          <li key={`${e.type}-${e.id}`}>
            {e.type === 'bill' ? <Link to={`${billBase}/${e.id}`} className="block hover:bg-slate-50">{body}</Link> : body}
          </li>
        )
      })}
    </ul>
  )
}

function IPaidForm({ rows }: { rows: LedgerRow[] }) {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [pumpId, setPumpId] = useState<number>(rows[0]?.pump.id ?? 0)
  const [fields, setFields] = useState<PaymentFieldValues>(EMPTY_PAYMENT)
  const claim = useMutation({
    mutationFn: () => createPayment({
      pump_id: pumpId, amount_taka: Number(fields.amount), method: fields.method,
      bkash_trx_id: fields.trx.trim() || undefined, note: fields.note.trim() || undefined,
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['ledger'] })
      setFields(EMPTY_PAYMENT)
      setOpen(false)
    },
  })
  const errors = fieldErrors(t, claim.error)
  if (!open) {
    return (
      <div>
        {claim.isSuccess && <p className="mb-2 rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900" aria-live="polite">{t('ledger.claim_sent')}</p>}
        <Button variant="secondary" onClick={() => setOpen(true)}>{t('ledger.i_paid')}</Button>
      </div>
    )
  }
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    claim.mutate()
  }
  return (
    <Card title={t('ledger.i_paid')}>
      <p className="mb-3 text-sm text-slate-600">{t('ledger.i_paid_hint')}</p>
      <form onSubmit={onSubmit} className="space-y-3">
        {rows.length > 1 && (
          <Select label={t('book.pump')} value={pumpId} onChange={(e) => setPumpId(Number(e.target.value))}>
            {rows.map((r) => <option key={r.pump.id} value={r.pump.id}>{r.pump.name}</option>)}
          </Select>
        )}
        <PaymentFields value={fields} onChange={setFields} errors={errors} />
        {claim.isError && !Object.keys(errors).length && <p role="alert" className="text-red-700">{errorMessage(t, claim.error)}</p>}
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button type="submit" disabled={claim.isPending || !(Number(fields.amount) > 0)}>{t('ledger.send_claim')}</Button>
          <Button variant="secondary" onClick={() => setOpen(false)}>{t('common.cancel')}</Button>
        </div>
      </form>
    </Card>
  )
}

export default function FarmerLedger() {
  const { t } = useTranslation()
  const ledger = useQuery({ queryKey: ['ledger', 'mine'], queryFn: () => getLedger() })
  if (ledger.isPending) return <SkeletonList />
  if (ledger.isError) return <p className="text-red-700">{errorMessage(t, ledger.error)}</p>
  const { rows, entries = [] } = ledger.data
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.ledger')}</h1>
      {rows.length === 0 ? (
        <EmptyState title={t('ledger.empty')} />
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-2">{rows.map((r) => <SummaryCard key={r.pump.id} row={r} />)}</div>
          <IPaidForm rows={rows} />
          <Card title={t('ledger.entries')}><EntryList entries={entries} billBase="/f/bills" /></Card>
        </>
      )}
    </div>
  )
}

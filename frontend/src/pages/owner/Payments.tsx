import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { confirmPayment, createPayment, listPayments, listPumps, pumpFarmers, rejectPayment } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { Payment } from '../../api/types.ts'
import { runOrQueue } from '../../offline/outbox.ts'
import PaymentFields, { EMPTY_PAYMENT, type PaymentFieldValues } from '../../components/PaymentFields.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import Select from '../../components/ui/Select.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { dateTime, phone as fmtPhone, taka } from '../../i18n/format.ts'

function RecordForm() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const [params] = useSearchParams()
  const pumps = useQuery({ queryKey: ['pumps'], queryFn: () => listPumps() })
  const [pumpId, setPumpId] = useState<number | null>(params.get('pump') ? Number(params.get('pump')) : null)
  const pump = pumpId ?? pumps.data?.results[0]?.id ?? null
  const farmers = useQuery({ queryKey: ['pumps', pump, 'farmers'], queryFn: () => pumpFarmers(pump!), enabled: pump !== null })
  const [farmerId, setFarmerId] = useState<number | null>(params.get('farmer') ? Number(params.get('farmer')) : null)
  const [fields, setFields] = useState<PaymentFieldValues>({ ...EMPTY_PAYMENT, amount: params.get('amount') ?? '' })
  const record = useMutation({
    mutationFn: () => {
      const body = {
        pump_id: pump!, farmer_id: farmerId ?? undefined, amount_taka: Number(fields.amount), method: fields.method,
        bkash_trx_id: fields.trx.trim() || undefined, note: fields.note.trim() || undefined,
      }
      // Offline (or network error): queued with the same client_uuid, so it is recorded once.
      return runOrQueue('payment_record', body, (clientUuid) => createPayment({ ...body, client_uuid: clientUuid }))
    },
    onSuccess: (res) => {
      if (!res.queued) {
        qc.invalidateQueries({ queryKey: ['payments'] })
        qc.invalidateQueries({ queryKey: ['ledger'] })
        qc.invalidateQueries({ queryKey: ['bills'] })
      }
      setFields(EMPTY_PAYMENT)
    },
  })
  const errors = fieldErrors(t, record.error)
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    record.mutate()
  }
  const farmerList = farmers.data?.results ?? []

  return (
    <Card title={t('payment.record_title')}>
      <form onSubmit={onSubmit} className="space-y-3">
        {(pumps.data?.results.length ?? 0) > 1 && (
          <Select label={t('book.pump')} value={pump ?? ''} onChange={(e) => { setPumpId(Number(e.target.value)); setFarmerId(null) }}>
            {pumps.data!.results.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </Select>
        )}
        <Select label={t('payment.farmer')} value={farmerId ?? ''} error={errors.farmer_id}
                onChange={(e) => setFarmerId(e.target.value ? Number(e.target.value) : null)}>
          <option value="">{t('payment.choose_farmer')}</option>
          {farmerList.map((f) => <option key={f.id} value={f.id}>{f.name} ({fmtPhone(f.phone, i18n.language)})</option>)}
        </Select>
        <PaymentFields value={fields} onChange={setFields} errors={errors} />
        {record.isSuccess && (
          <p className="rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900" aria-live="polite">
            {record.data.queued ? t('offline.payment_queued') : t('payment.recorded')}
          </p>
        )}
        {record.isError && !Object.keys(errors).length && <p role="alert" className="text-red-700">{errorMessage(t, record.error)}</p>}
        <Button type="submit" block disabled={record.isPending || !farmerId || !(Number(fields.amount) > 0)}>
          {t('payment.record')}
        </Button>
      </form>
    </Card>
  )
}

function PaymentRow({ p }: { p: Payment }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const qc = useQueryClient()
  const decide = useMutation({
    mutationFn: (ok: boolean) => (ok ? confirmPayment(p.id) : rejectPayment(p.id)),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['payments'] })
      qc.invalidateQueries({ queryKey: ['ledger'] })
    },
  })
  const tone = p.status === 'confirmed' ? 'green' : p.status === 'rejected' ? 'red' : 'amber'
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium">{p.farmer.name} · {taka(p.amount_taka, lang)} · {t(`payment.${p.method}`)}</p>
          <p className="text-sm text-slate-500">
            {dateTime(p.created_at, lang)}{p.bkash_trx_id ? ` · TrxID ${p.bkash_trx_id}` : ''}{p.note ? ` · ${p.note}` : ''}
          </p>
        </div>
        <Badge tone={tone}>{t(`status.payment.${p.status}`)}</Badge>
      </div>
      {p.status === 'farmer_claimed' && (
        <div className="mt-2 flex gap-2">
          <Button onClick={() => decide.mutate(true)} disabled={decide.isPending}>{t('payment.confirm')}</Button>
          <Button variant="danger" onClick={() => decide.mutate(false)} disabled={decide.isPending}>{t('payment.reject')}</Button>
        </div>
      )}
      {decide.isError && <p role="alert" className="mt-1 text-sm text-red-700">{errorMessage(t, decide.error)}</p>}
    </li>
  )
}

export default function Payments() {
  const { t } = useTranslation()
  const claims = useQuery({ queryKey: ['payments', 'claims'], queryFn: () => listPayments({ status: 'farmer_claimed' }) })
  const recent = useQuery({ queryKey: ['payments', 'all'], queryFn: () => listPayments() })
  const claimList = claims.data?.results ?? []
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.payments')}</h1>
      <div className="grid gap-4 lg:grid-cols-2">
        <RecordForm />
        <div className="space-y-4">
          <Card title={t('payment.claims_title')}>
            {claims.isPending && <SkeletonList />}
            {claims.data && claimList.length === 0 && <p className="text-slate-500">{t('payment.no_claims')}</p>}
            <ul className="divide-y divide-slate-100">{claimList.map((p) => <PaymentRow key={p.id} p={p} />)}</ul>
          </Card>
          <Card title={t('payment.recent_title')}>
            {recent.isPending && <SkeletonList />}
            {recent.data && recent.data.results.length === 0 && <p className="text-slate-500">{t('payment.none')}</p>}
            <ul className="divide-y divide-slate-100">
              {recent.data?.results.filter((p) => p.status !== 'farmer_claimed').slice(0, 20).map((p) => <PaymentRow key={p.id} p={p} />)}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  )
}

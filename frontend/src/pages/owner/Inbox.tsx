import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { confirmBooking, listBookings, removeBooking } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { Booking } from '../../api/types.ts'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Modal from '../../components/ui/Modal.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { controlCls } from '../../components/ui/Input.tsx'
import { date as fmtDate, num, phone as fmtPhone, taka, timeOf } from '../../i18n/format.ts'
import { useAreaText } from '../../lib/area.ts'

const PRESETS = ['pump_repair', 'double_booked', 'other'] as const
type Preset = (typeof PRESETS)[number]

function RequestCard({ b, onRemove }: { b: Booking; onRemove: (b: Booking) => void }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const qc = useQueryClient()
  const confirm = useMutation({
    mutationFn: () => confirmBooking(b.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['bookings'] }),
  })
  const bigha = Math.round((b.plot.area_decimal / 33) * 100) / 100
  const areaText = useAreaText()
  const preview = b.season_preview
  const perBigha = preview !== null || b.billing_mode === 'per_bigha'
  return (
    <li className={`rounded-xl border bg-white p-4 shadow-sm ${b.is_priority ? 'border-blue-300' : 'border-slate-200'}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-lg font-semibold">{b.farmer.name}</p>
        <div className="flex flex-wrap gap-1.5">
          <Badge tone={perBigha ? 'green' : 'slate'}>{t(perBigha ? 'billing.mode.per_bigha' : 'billing.mode.hourly')}</Badge>
          {b.is_priority && <Badge tone="blue">{t('inbox.priority')}</Badge>}
          <BookingStatusBadge status={b.status} />
        </div>
      </div>
      <a href={`tel:+${b.farmer.phone}`} className="inline-flex min-h-11 items-center font-mono text-emerald-700">
        {fmtPhone(b.farmer.phone, lang)}
      </a>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-slate-500">{t('booking.when')}</dt>
        <dd className="font-medium">{fmtDate(b.date, lang)} · {timeOf(b.slot_start, lang)}⁠–⁠{timeOf(b.slot_end, lang)}</dd>
        <dt className="text-slate-500">{t('booking.plot')}</dt>
        <dd>{b.plot.name} · {t('plot.area_both', { bigha: num(bigha, lang), decimal: num(b.plot.area_decimal, lang) })}</dd>
        <dt className="text-slate-500">{t('booking.pump')}</dt><dd>{b.pump.name}</dd>
        <dt className="text-slate-500">{t('booking.code_label')}</dt><dd className="font-mono">{b.code}</dd>
      </dl>
      {preview && (
        <p className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          {preview.has_agreement
            ? t('season.inbox_existing')
            : preview.bigha_rate && preview.total_taka !== null
              ? t('season.inbox_new', { area: areaText(preview.area_decimal), rate: taka(preview.bigha_rate, lang),
                                        total: taka(preview.total_taka, lang) })
              : t('season.preview_no_rate')}
        </p>
      )}
      {confirm.isError && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage(t, confirm.error)}</p>}
      <div className="mt-3 flex flex-col gap-2 sm:flex-row">
        {b.status === 'requested' && (
          <Button onClick={() => confirm.mutate()} disabled={confirm.isPending}>{t('inbox.confirm')}</Button>
        )}
        <Button variant="danger" onClick={() => onRemove(b)}>{t('inbox.remove')}</Button>
      </div>
    </li>
  )
}

function RemoveDialog({ booking, onClose }: { booking: Booking | null; onClose: () => void }) {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const [preset, setPreset] = useState<Preset>('pump_repair')
  const [text, setText] = useState('')
  const reason = preset === 'other' ? text.trim() : t(`inbox.reason.${preset}`) + (text.trim() ? ` — ${text.trim()}` : '')
  const remove = useMutation({
    mutationFn: () => removeBooking(booking!.id, reason),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['bookings'] })
      setText('')
      onClose()
    },
  })
  const errors = fieldErrors(t, remove.error)
  return (
    <Modal open={booking !== null} title={t('inbox.remove_title')} onClose={onClose}
           footer={<>
             <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
             <Button variant="danger" disabled={!reason || remove.isPending} onClick={() => remove.mutate()}>{t('inbox.remove')}</Button>
           </>}>
      <p className="mb-3 text-slate-600">{t('inbox.remove_body', { name: booking?.farmer.name ?? '' })}</p>
      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-medium text-slate-700">{t('inbox.reason_label')}</legend>
        {PRESETS.map((p) => (
          <label key={p} className="flex min-h-11 items-center gap-3 rounded-lg border border-slate-200 px-3">
            <input type="radio" name="reason" className="h-5 w-5 accent-emerald-700" checked={preset === p}
                   onChange={() => setPreset(p)} />
            {t(`inbox.reason.${p}`)}
          </label>
        ))}
      </fieldset>
      <label className="mt-3 block">
        <span className="mb-1 block text-sm font-medium text-slate-700">
          {preset === 'other' ? t('inbox.reason_text_required') : t('inbox.reason_text_optional')}
        </span>
        <textarea className={`${controlCls} min-h-20 py-2`} maxLength={150} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      {remove.isError && (
        <p role="alert" className="mt-2 text-sm text-red-700">{errors.reason ?? errorMessage(t, remove.error)}</p>
      )}
    </Modal>
  )
}

export default function Inbox() {
  const { t } = useTranslation()
  const requests = useQuery({ queryKey: ['bookings', 'requested'], queryFn: () => listBookings({ status: 'requested' }) })
  const confirmed = useQuery({
    queryKey: ['bookings', 'confirmed-upcoming'],
    queryFn: () => listBookings({ status: 'confirmed', upcoming: true }),
  })
  const [removing, setRemoving] = useState<Booking | null>(null)
  const reqList = requests.data?.results ?? []
  const confList = confirmed.data?.results ?? []

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h1 className="text-2xl font-bold text-emerald-800">{t('inbox.title')}</h1>
        {requests.isPending && <SkeletonList />}
        {requests.isError && <p className="text-red-700">{errorMessage(t, requests.error)}</p>}
        {requests.data && reqList.length === 0 && <EmptyState title={t('inbox.empty')} />}
        {reqList.length > 0 && (
          <ul className="grid gap-3 lg:grid-cols-2">{reqList.map((b) => <RequestCard key={b.id} b={b} onRemove={setRemoving} />)}</ul>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">{t('inbox.confirmed_title')}</h2>
        {confirmed.data && confList.length === 0 && <p className="text-slate-600">{t('inbox.confirmed_empty')}</p>}
        {confList.length > 0 && (
          <ul className="grid gap-3 lg:grid-cols-2">{confList.map((b) => <RequestCard key={b.id} b={b} onRemove={setRemoving} />)}</ul>
        )}
      </section>

      <RemoveDialog booking={removing} onClose={() => setRemoving(null)} />
    </div>
  )
}

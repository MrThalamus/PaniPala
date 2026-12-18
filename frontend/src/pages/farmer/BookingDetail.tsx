import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useParams } from 'react-router-dom'
import { cancelBooking, getBill, getBooking, getLive } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { BookingDetail as BookingDetailType } from '../../api/types.ts'
import BillCard from '../../components/BillCard.tsx'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import EventLog from '../../components/EventLog.tsx'
import RunRecord from '../../components/RunRecord.tsx'
import TurnTimer, { useTicking } from '../../components/TurnTimer.tsx'
import { amountFor } from '../../lib/billing.ts'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import Modal from '../../components/ui/Modal.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { date as fmtDate, digits, duration, num, taka, timeOf } from '../../i18n/format.ts'
import { useAreaText } from '../../lib/area.ts'

const CANCEL_BEFORE_MS = 2 * 60 * 60 * 1000
const POLL_MS = Number(import.meta.env.VITE_POLL_MS ?? 5000)
const LIVE_STATUSES = ['confirmed', 'running', 'paused']

/** Farmer's live view: queue position, running timer, pause banner, expected end, estimate, events. */
function LiveSection({ booking }: { booking: BookingDetailType }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const polling = LIVE_STATUSES.includes(booking.status)
  const live = useQuery({
    queryKey: ['bookings', booking.id, 'live'],
    queryFn: () => getLive(booking.id),
    refetchInterval: polling ? POLL_MS : false,
    refetchIntervalInBackground: false,
  })
  const bill = useQuery({
    queryKey: ['bills', booking.bill_id],
    queryFn: () => getBill(booking.bill_id!),
    enabled: !!booking.bill_id,
  })
  const ticking = useTicking(live.data, live.dataUpdatedAt)
  if (live.isPending) return <Spinner />
  if (live.isError) return <p className="text-red-700">{errorMessage(t, live.error)}</p>
  const l = live.data
  const lastPause = [...l.events].reverse().find((e) => e.type === 'pause')

  return (
    <>
      {booking.status === 'confirmed' && (
        <Card>
          <p className="text-center text-lg font-semibold" aria-live="polite">
            {l.queue_position === 0
              ? t('live.you_are_next')
              : t('live.ahead_of_you', { n: num(l.queue_position, lang), count: l.queue_position })}
          </p>
          <p className="mt-1 text-center text-slate-600">{t('live.slot_starts', { time: timeOf(booking.slot_start, lang) })}</p>
        </Card>
      )}
      {(booking.status === 'running' || booking.status === 'paused') && (
        <Card>
          {booking.status === 'paused' && lastPause && (
            <p className="mb-4 rounded-lg bg-orange-50 px-3 py-2 text-center font-semibold text-orange-900" role="status">
              {t('live.paused_banner', { reason: t(`reason.${lastPause.reason}`), time: timeOf(lastPause.effective_time, lang) })}
            </p>
          )}
          <TurnTimer live={l} fetchedAt={live.dataUpdatedAt} />
          <dl className="mx-auto mt-4 grid max-w-sm grid-cols-2 gap-2 text-center text-sm">
            <div className="rounded-lg bg-slate-50 p-2">
              <dt className="text-slate-500">{t('live.expected_end')}</dt>
              <dd className="font-semibold">{timeOf(l.expected_end, lang)}</dd>
            </div>
            {booking.billing_mode === 'per_bigha' ? (
              <div className="rounded-lg bg-emerald-50 p-2">
                <dt className="text-slate-500">{t('billing.mode.per_bigha')}</dt>
                <dd className="font-semibold text-emerald-800">{t('season.plan_label')}</dd>
              </div>
            ) : (
              <div className="rounded-lg bg-slate-50 p-2">
                <dt className="text-slate-500">{t('live.estimate')}</dt>
                <dd className="font-semibold">{taka(amountFor(Math.floor(ticking.run / 60), l.locked_rate ?? 0), lang)}</dd>
              </div>
            )}
          </dl>
          {ticking.overrun > 0 && (
            <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-center text-amber-900">
              {t('live.overrun_farmer', { time: duration(ticking.overrun, lang) })}
            </p>
          )}
        </Card>
      )}
      {bill.data && <BillCard bill={bill.data} href={`/f/bills/${bill.data.id}`} />}
      {booking.status === 'completed' && booking.billing_mode === 'per_bigha' && (
        <RunRecord runSeconds={booking.run_seconds} pausedSeconds={booking.paused_seconds} seasonHref="/f/season" />
      )}
      {l.events.length > 0 && (
        <Card title={t('live.events')}>
          <EventLog events={l.events} />
        </Card>
      )}
    </>
  )
}

export default function BookingDetail() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const id = Number(useParams().id)
  const areaText = useAreaText()
  const location = useLocation()
  const qc = useQueryClient()
  const [asking, setAsking] = useState(false)
  const booking = useQuery({
    queryKey: ['bookings', id],
    queryFn: () => getBooking(id),
    // keep status / bill_id fresh while the turn is live
    refetchInterval: (q) => (q.state.data && LIVE_STATUSES.includes(q.state.data.status) ? POLL_MS : false),
    refetchIntervalInBackground: false,
  })
  const cancel = useMutation({
    mutationFn: () => cancelBooking(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['bookings'] })
      setAsking(false)
    },
  })

  if (booking.isPending) return <Spinner />
  if (booking.isError) return <p className="text-red-700">{errorMessage(t, booking.error)}</p>
  const b = booking.data
  const justCreated = (location.state as { created?: boolean } | null)?.created && b.status === 'requested'
  const cancellable = (b.status === 'requested' || b.status === 'confirmed')
  const tooLate = new Date(b.slot_start).getTime() - Date.now() < CANCEL_BEFORE_MS

  return (
    <div className="space-y-4">
      <Link to="/f/bookings" className="inline-flex min-h-11 items-center text-emerald-700">← {t('nav.bookings')}</Link>
      {justCreated && (
        <p className="rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900" aria-live="polite">{t('booking.created')}</p>
      )}

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold">{fmtDate(b.date, lang)}</h1>
            <p className="text-lg">{timeOf(b.slot_start, lang)}⁠–⁠{timeOf(b.slot_end, lang)}</p>
          </div>
          <BookingStatusBadge status={b.status} />
        </div>
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
          <dt className="text-slate-500">{t('booking.pump')}</dt><dd>{b.pump.name}</dd>
          <dt className="text-slate-500">{t('booking.plot')}</dt><dd>{b.plot.name}</dd>
          <dt className="text-slate-500">{t('booking.slot')}</dt><dd>{digits(String(b.slot_no), lang)}</dd>
          <dt className="text-slate-500">{t('booking.code_label')}</dt><dd className="font-mono">{b.code}</dd>
          <dt className="text-slate-500">{t('booking.rate')}</dt>
          <dd>{b.billing_mode === 'per_bigha' ? t('billing.mode.per_bigha')
            : b.locked_rate ? t('booking.rate_locked', { rate: taka(b.locked_rate, lang) }) : t('booking.rate_pending')}</dd>
        </dl>
        {b.season_preview && b.season_preview.total_taka !== null && b.season_preview.bigha_rate && (
          <p className="mt-4 rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900">
            {b.season_preview.has_agreement
              ? t('season.preview_existing', { total: taka(b.season_preview.total_taka, lang) })
              : t('season.preview_new', {
                area: areaText(b.season_preview.area_decimal), rate: taka(b.season_preview.bigha_rate, lang),
                total: taka(b.season_preview.total_taka, lang), n: num(b.season_preview.installments, lang),
              })}
          </p>
        )}
        {b.status === 'requested' && <p className="mt-4 text-slate-600">{t('booking.waiting_owner')}</p>}
        {b.status === 'removed' && b.removal_reason && (
          <p className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-red-900">{t('booking.removed_reason', { reason: b.removal_reason })}</p>
        )}
        {b.is_priority && <p className="mt-4 rounded-lg bg-blue-50 px-3 py-2 text-blue-900">{t('booking.priority_note')}</p>}
      </Card>

      {[...LIVE_STATUSES, 'completed'].includes(b.status) && <LiveSection booking={b} />}

      {cancellable && (
        <Card>
          {tooLate ? (
            <p className="text-slate-600">{t('booking.cancel_too_late')}</p>
          ) : (
            <>
              <p className="mb-3 text-slate-600">{t('booking.cancel_hint')}</p>
              <Button variant="danger" onClick={() => setAsking(true)}>{t('booking.cancel')}</Button>
            </>
          )}
        </Card>
      )}

      <Modal open={asking} title={t('booking.cancel_confirm_title')} onClose={() => setAsking(false)}
             footer={<>
               <Button variant="secondary" onClick={() => setAsking(false)}>{t('common.cancel')}</Button>
               <Button variant="danger" disabled={cancel.isPending} onClick={() => cancel.mutate()}>{t('booking.cancel_yes')}</Button>
             </>}>
        <p>{t('booking.cancel_confirm_body', { date: fmtDate(b.date, lang), time: timeOf(b.slot_start, lang) })}</p>
        {cancel.isError && <p role="alert" className="mt-3 text-red-700">{errorMessage(t, cancel.error)}</p>}
      </Modal>
    </div>
  )
}

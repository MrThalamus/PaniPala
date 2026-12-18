import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { getBill, getBooking, getLive, postTurnEvent } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { BookingStatus, Live, PauseReason, TurnEventType } from '../../api/types.ts'
import BillCard from '../../components/BillCard.tsx'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import EventLog from '../../components/EventLog.tsx'
import RunRecord from '../../components/RunRecord.tsx'
import TurnTimer, { useTicking } from '../../components/TurnTimer.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import { controlCls } from '../../components/ui/Input.tsx'
import Modal from '../../components/ui/Modal.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { amountFor } from '../../lib/billing.ts'
import { applyQueued, queuedTurnEvents, runOrQueue, type QueuedOr } from '../../offline/outbox.ts'
import { useOutbox } from '../../offline/useOutbox.ts'
import { date as fmtDate, duration, num, taka, timeOf } from '../../i18n/format.ts'

const POLL_MS = Number(import.meta.env.VITE_POLL_MS ?? 5000)
const REASONS: PauseReason[] = ['power_cut', 'pump_fault', 'farmer_request', 'other']

export default function TurnControl() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const booking = useQuery({ queryKey: ['bookings', id], queryFn: () => getBooking(id) })
  const active = booking.data && ['confirmed', 'running', 'paused'].includes(booking.data.status)
  const live = useQuery({
    queryKey: ['bookings', id, 'live'],
    queryFn: () => getLive(id),
    refetchInterval: active ? POLL_MS : false,
    refetchIntervalInBackground: false,
  })
  const billId = booking.data?.bill_id
  const bill = useQuery({ queryKey: ['bills', billId], queryFn: () => getBill(billId!), enabled: !!billId })

  // Offline: show the server snapshot plus this turn's queued (unsynced) events, computed locally.
  const { queued: outboxQueued } = useOutbox()
  const queuedHere = useMemo(() => queuedTurnEvents(outboxQueued, id), [outboxQueued, id])
  const display = useMemo(() => {
    if (!live.data || !booking.data || queuedHere.length === 0) return { live: live.data, fetchedAt: live.dataUpdatedAt }
    const now = new Date()
    return {
      live: applyQueued(live.data, queuedHere, now, booking.data.slot_start, booking.data.slot_end),
      fetchedAt: now.getTime(),
    }
  }, [live.data, live.dataUpdatedAt, booking.data, queuedHere])
  const ticking = useTicking(display.live, display.fetchedAt)

  const [pauseOpen, setPauseOpen] = useState(false)
  const [stopOpen, setStopOpen] = useState(false)
  const [reason, setReason] = useState<PauseReason>('power_cut')
  const [note, setNote] = useState('')

  const send = useMutation({
    mutationFn: (v: { type: TurnEventType; reason?: PauseReason; note?: string }) =>
      runOrQueue('turn_event', { booking_id: id, ...v },
        (clientUuid, deviceTime) => postTurnEvent(id, { ...v, device_time: deviceTime, client_uuid: clientUuid })),
    onSuccess: (res: QueuedOr<Live>) => {
      if (!res.queued) {
        qc.setQueryData(['bookings', id, 'live'], res.data)
        qc.invalidateQueries({ queryKey: ['bookings', id] })
        qc.invalidateQueries({ queryKey: ['pumps'] })
      }
      setPauseOpen(false)
      setStopOpen(false)
      setNote('')
    },
  })

  if (booking.isPending || live.isPending) return <Spinner />
  if (booking.isError) return <p className="text-red-700">{errorMessage(t, booking.error)}</p>
  if (live.isError) return <p className="text-red-700">{errorMessage(t, live.error)}</p>
  const b = booking.data
  const l = display.live ?? live.data
  // With queued events the turn's state comes from the local computation.
  const localStatus = { running: 'running', paused: 'paused', stopped: 'completed' } as const
  const status: BookingStatus = queuedHere.length > 0 && l.status !== 'not_started' ? localStatus[l.status] : b.status
  const stopMinutes = Math.floor(ticking.run / 60)
  const rate = b.locked_rate ?? 0
  const perBigha = b.billing_mode === 'per_bigha' // no per-turn bill: hide the ৳ estimate

  return (
    <div className="space-y-4">
      <Link to="/o/today" className="inline-flex min-h-11 items-center text-emerald-700">← {t('nav.today')}</Link>

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <h1 className="text-xl font-bold">{b.farmer.name}</h1>
            <p className="text-slate-600">{b.plot.name} · {fmtDate(b.date, lang)} · {timeOf(b.slot_start, lang)}⁠–⁠{timeOf(b.slot_end, lang)}</p>
          </div>
          <BookingStatusBadge status={status} />
        </div>
      </Card>

      <Card>
        <TurnTimer live={l} fetchedAt={display.fetchedAt} />
        <dl className="mx-auto mt-4 grid max-w-sm grid-cols-2 gap-2 text-center text-sm">
          <div className="rounded-lg bg-slate-50 p-2">
            <dt className="text-slate-500">{t('live.expected_end')}</dt>
            <dd className="font-semibold">{timeOf(l.expected_end, lang)}</dd>
          </div>
          {perBigha ? (
            <div className="rounded-lg bg-emerald-50 p-2">
              <dt className="text-slate-500">{t('billing.mode.per_bigha')}</dt>
              <dd className="font-semibold text-emerald-800">{t('season.plan_label')}</dd>
            </div>
          ) : (
            <div className="rounded-lg bg-slate-50 p-2">
              <dt className="text-slate-500">{t('live.estimate')}</dt>
              <dd className="font-semibold">{taka(amountFor(stopMinutes, rate), lang)}</dd>
            </div>
          )}
          {l.makeup_seconds > 0 && (
            <div className="col-span-2 rounded-lg bg-slate-50 p-2">
              <dt className="text-slate-500">{t('live.makeup')}</dt>
              <dd className="font-semibold">{duration(l.makeup_seconds, lang)}</dd>
            </div>
          )}
        </dl>
        {ticking.overrun > 0 && (
          <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 font-semibold text-red-800">
            {t('live.overrun_owner', { time: duration(ticking.overrun, lang) })}
          </p>
        )}

        {queuedHere.length > 0 && (
          <p className="mt-4 rounded-lg bg-slate-100 px-3 py-2 text-slate-800" aria-live="polite">
            {t('offline.turn_queued', { n: num(queuedHere.length, lang) })}
          </p>
        )}
        {send.isError && <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-red-800">{errorMessage(t, send.error)}</p>}

        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {status === 'confirmed' && (
            <Button className="min-h-14 text-lg sm:col-span-2" onClick={() => send.mutate({ type: 'start' })} disabled={send.isPending}>
              ▶ {t('turn.start')}
            </Button>
          )}
          {status === 'running' && (
            <Button className="min-h-14 bg-orange-600 text-lg hover:bg-orange-700" onClick={() => setPauseOpen(true)}>
              ❚❚ {t('turn.pause')}
            </Button>
          )}
          {status === 'paused' && (
            <Button className="min-h-14 text-lg" onClick={() => send.mutate({ type: 'resume' })} disabled={send.isPending}>
              ▶ {t('turn.resume')}
            </Button>
          )}
          {(status === 'running' || status === 'paused') && (
            <Button variant="danger" className="min-h-14 text-lg" onClick={() => setStopOpen(true)}>■ {t('turn.stop')}</Button>
          )}
        </div>
      </Card>

      {bill.data && <BillCard bill={bill.data} href={`/o/bills/${bill.data.id}`} />}
      {perBigha && status === 'completed' && (
        <RunRecord runSeconds={b.run_seconds ?? ticking.run} pausedSeconds={b.paused_seconds ?? l.paused_seconds}
                   seasonHref="/o/season" />
      )}

      <Card title={t('live.events')}>
        <EventLog events={l.events} />
      </Card>

      <Modal open={pauseOpen} title={t('turn.pause_title')} onClose={() => setPauseOpen(false)}
             footer={<>
               <Button variant="secondary" onClick={() => setPauseOpen(false)}>{t('common.cancel')}</Button>
               <Button className="bg-orange-600 hover:bg-orange-700" disabled={send.isPending}
                       onClick={() => send.mutate({ type: 'pause', reason, note: note.trim() || undefined })}>{t('turn.pause')}</Button>
             </>}>
        <fieldset className="grid gap-2">
          <legend className="mb-2 text-slate-600">{t('turn.pause_reason')}</legend>
          {REASONS.map((r) => (
            <label key={r} className={`flex min-h-12 items-center gap-3 rounded-lg border-2 px-3 ${reason === r ? 'border-orange-500 bg-orange-50' : 'border-slate-200'}`}>
              <input type="radio" name="pause-reason" className="h-5 w-5 accent-orange-600" checked={reason === r} onChange={() => setReason(r)} />
              <span className="font-medium">{t(`reason.${r}`)}</span>
            </label>
          ))}
        </fieldset>
        <label className="mt-3 block">
          <span className="mb-1 block text-sm text-slate-600">{t('turn.note_optional')}</span>
          <input className={controlCls} maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
        </label>
      </Modal>

      <Modal open={stopOpen} title={t('turn.stop_title')} onClose={() => setStopOpen(false)}
             footer={<>
               <Button variant="secondary" onClick={() => setStopOpen(false)}>{t('common.cancel')}</Button>
               <Button variant="danger" disabled={send.isPending} onClick={() => send.mutate({ type: 'stop' })}>{t('turn.stop_yes')}</Button>
             </>}>
        <p className="text-lg">
          {perBigha
            ? t('season.stop_summary', { minutes: num(stopMinutes, lang) })
            : t('turn.stop_summary', { minutes: num(stopMinutes, lang), rate: taka(rate, lang), amount: taka(amountFor(stopMinutes, rate), lang) })}
        </p>
        <p className="mt-2 text-sm text-slate-600">{t('turn.stop_hint')}</p>
      </Modal>
    </div>
  )
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useParams } from 'react-router-dom'
import { cancelBooking, getBooking } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import BookingStatusBadge from '../../components/BookingStatusBadge.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import Modal from '../../components/ui/Modal.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { date as fmtDate, digits, taka, timeOf } from '../../i18n/format.ts'

const CANCEL_BEFORE_MS = 2 * 60 * 60 * 1000

export default function BookingDetail() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const id = Number(useParams().id)
  const location = useLocation()
  const qc = useQueryClient()
  const [asking, setAsking] = useState(false)
  const booking = useQuery({ queryKey: ['bookings', id], queryFn: () => getBooking(id) })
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
            <p className="text-lg">{timeOf(b.slot_start, lang)}–{timeOf(b.slot_end, lang)}</p>
          </div>
          <BookingStatusBadge status={b.status} />
        </div>
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
          <dt className="text-slate-500">{t('booking.pump')}</dt><dd>{b.pump.name}</dd>
          <dt className="text-slate-500">{t('booking.plot')}</dt><dd>{b.plot.name}</dd>
          <dt className="text-slate-500">{t('booking.slot')}</dt><dd>{digits(String(b.slot_no), lang)}</dd>
          <dt className="text-slate-500">{t('booking.code_label')}</dt><dd className="font-mono">{b.code}</dd>
          <dt className="text-slate-500">{t('booking.rate')}</dt>
          <dd>{b.locked_rate ? t('booking.rate_locked', { rate: taka(b.locked_rate, lang) }) : t('booking.rate_pending')}</dd>
        </dl>
        {b.status === 'requested' && <p className="mt-4 text-slate-600">{t('booking.waiting_owner')}</p>}
        {b.status === 'removed' && b.removal_reason && (
          <p className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-red-900">{t('booking.removed_reason', { reason: b.removal_reason })}</p>
        )}
        {b.is_priority && <p className="mt-4 rounded-lg bg-blue-50 px-3 py-2 text-blue-900">{t('booking.priority_note')}</p>}
      </Card>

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

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { getSubscription, refreshSubscription, subscribePlan, unsubscribePlan } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { Subscription as Sub, SubscriptionStatus } from '../../api/types.ts'
import { useAuth } from '../../auth/AuthContext.tsx'
import Badge, { type BadgeTone } from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import Modal from '../../components/ui/Modal.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { dateTime, digits, taka } from '../../i18n/format.ts'

const TONE: Record<SubscriptionStatus, BadgeTone> = { REGISTERED: 'green', PENDING: 'amber', UNREGISTERED: 'slate' }

export default function Subscription() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { user } = useAuth()
  const qc = useQueryClient()
  const sub = useQuery({ queryKey: ['subscription'], queryFn: getSubscription })
  const [confirming, setConfirming] = useState<'subscribe' | 'unsubscribe' | null>(null)

  const onDone = (s: Sub) => {
    qc.setQueryData(['subscription'], s)
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['pumps'] })
    setConfirming(null)
  }
  const change = useMutation({
    mutationFn: (action: 'subscribe' | 'unsubscribe') => (action === 'subscribe' ? subscribePlan() : unsubscribePlan()),
    onSuccess: onDone,
  })
  const refresh = useMutation({ mutationFn: refreshSubscription, onSuccess: onDone })

  if (sub.isPending) return <Spinner />
  if (sub.isError) return <p className="text-red-700">{errorMessage(t, sub.error)}</p>
  const s = sub.data
  const active = s.status === 'REGISTERED'
  const busy = change.isPending || refresh.isPending
  const err = change.error ?? refresh.error

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('plan.title')}</h1>

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-3xl font-bold text-emerald-800">
              {taka(s.price_taka, lang)}<span className="text-base font-normal text-slate-600"> / {t('plan.month')}</span>
            </p>
            <p className="text-slate-600">{t('plan.charged_to')}</p>
          </div>
          <Badge tone={TONE[s.status]}>{t(`plan.status.${s.status}`)}</Badge>
        </div>

        <ul className="mt-4 list-disc space-y-1 pl-5 text-slate-700">
          <li>{t('plan.benefit_bookings')}</li>
          <li>{t('plan.benefit_turns')}</li>
          <li>{t('plan.benefit_farmers_free')}</li>
        </ul>

        {s.status === 'PENDING' && (
          <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-amber-900" aria-live="polite">{t('plan.waiting')}</p>
        )}
        {!active && user && !user.is_banglalink && (
          <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{t('auth.non_banglalink')}</p>
        )}
        {err && <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-red-800">{errorMessage(t, err)}</p>}

        <div className="mt-5 flex flex-col gap-2 sm:flex-row">
          {active ? (
            <Button variant="danger" onClick={() => setConfirming('unsubscribe')} disabled={busy}>{t('plan.unsubscribe')}</Button>
          ) : (
            <Button className="min-h-12 text-lg" onClick={() => setConfirming('subscribe')} disabled={busy}>{t('plan.subscribe')}</Button>
          )}
          <Button variant="secondary" onClick={() => refresh.mutate()} disabled={busy}>{t('plan.refresh')}</Button>
        </div>
      </Card>

      <Card title={t('plan.details')}>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
          <dt className="text-slate-500">{t('plan.last_charge')}</dt>
          <dd>
            {s.last_charged_date
              ? `${digits(s.last_charged_date, lang)}${s.last_charged_amount ? ` · ${taka(Number(s.last_charged_amount), lang)}` : ''}`
              : '—'}
          </dd>
          <dt className="text-slate-500">{t('plan.frequency')}</dt>
          <dd>{s.frequency ? t(`plan.freq.${s.frequency}`, { defaultValue: s.frequency }) : '—'}</dd>
          <dt className="text-slate-500">{t('plan.last_update')}</dt>
          <dd>{s.last_notified_at ? dateTime(s.last_notified_at, lang) : '—'}</dd>
        </dl>
      </Card>

      <Modal open={confirming !== null} onClose={() => setConfirming(null)}
             title={confirming === 'unsubscribe' ? t('plan.unsubscribe_title') : t('plan.subscribe_title')}
             footer={<>
               <Button variant="secondary" onClick={() => setConfirming(null)}>{t('common.cancel')}</Button>
               <Button variant={confirming === 'unsubscribe' ? 'danger' : 'primary'} disabled={busy}
                       onClick={() => confirming && change.mutate(confirming)}>
                 {confirming === 'unsubscribe' ? t('plan.unsubscribe_yes') : t('plan.subscribe_yes')}
               </Button>
             </>}>
        <p>
          {confirming === 'unsubscribe'
            ? t('plan.unsubscribe_body')
            : t('plan.subscribe_body', { price: taka(s.price_taka, lang) })}
        </p>
      </Modal>
    </div>
  )
}

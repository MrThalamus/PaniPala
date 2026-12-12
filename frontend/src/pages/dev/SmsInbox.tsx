import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/client.ts'
import { devRunJobs, devSms, devSmsInbound, devSubscriptionNotify } from '../../api/endpoints.ts'
import type { SmsMessage, SubscriptionStatus } from '../../api/types.ts'
import LanguageToggle from '../../components/LanguageToggle.tsx'
import { dateTime, phone as fmtPhone } from '../../i18n/format.ts'

const POLL_MS = Number(import.meta.env.VITE_POLL_MS ?? 5000)

const inputCls =
  'min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-base focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/30'
const buttonCls =
  'min-h-11 rounded-lg bg-emerald-700 px-4 font-semibold text-white hover:bg-emerald-800 disabled:opacity-60'

function useErrorText() {
  const { t } = useTranslation()
  return (err: unknown) => {
    const code = err instanceof ApiError ? err.code : 'generic'
    return t(`error.${code}`, { defaultValue: t('error.generic') })
  }
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <h2 className="mb-3 font-semibold text-slate-800">{title}</h2>
      {children}
    </section>
  )
}

function Badge({ children, tone }: { children: ReactNode; tone: 'blue' | 'green' | 'red' | 'slate' | 'amber' }) {
  const tones = {
    blue: 'bg-blue-50 text-blue-800 ring-blue-200',
    green: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    red: 'bg-red-50 text-red-800 ring-red-200',
    slate: 'bg-slate-100 text-slate-700 ring-slate-200',
    amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${tones[tone]}`}>
      {children}
    </span>
  )
}

function MessageCard({ m }: { m: SmsMessage }) {
  const { t, i18n } = useTranslation()
  const incoming = m.direction === 'in'
  return (
    <li className={`rounded-xl border bg-white p-3 shadow-sm ${incoming ? 'border-blue-200' : 'border-slate-200'}`}>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Badge tone={incoming ? 'blue' : 'green'}>{incoming ? t('dev.direction_in') : t('dev.direction_out')}</Badge>
        <span className="font-mono font-semibold">{fmtPhone(m.phone, i18n.language)}</span>
        {m.user_name && <span className="text-slate-600">{m.user_name}</span>}
        <time className="ml-auto text-xs text-slate-500" dateTime={m.created_at}>
          {dateTime(m.created_at, i18n.language, true)}
        </time>
      </div>
      <p className="mt-2 break-words whitespace-pre-wrap">{m.body}</p>
      <div className="mt-2 flex flex-wrap gap-1.5">
        <Badge tone={m.status === 'failed' ? 'red' : 'slate'}>{t(`sms.status.${m.status}`)}</Badge>
        {m.delivery_status && (
          <Badge tone={m.delivery_status === 'DELIVERED' ? 'green' : 'amber'}>{m.delivery_status}</Badge>
        )}
        {m.kind && <Badge tone="slate">{m.kind}</Badge>}
        <Badge tone="slate">{m.mode}</Badge>
      </div>
      {m.error && <p className="mt-2 text-sm text-red-700">{m.error}</p>}
    </li>
  )
}

function SimulateSms() {
  const { t } = useTranslation()
  const errorText = useErrorText()
  const qc = useQueryClient()
  const [phone, setPhone] = useState('')
  const [message, setMessage] = useState('PANI HELP')
  const send = useMutation({
    mutationFn: () => devSmsInbound(phone, message),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dev-sms'] }),
  })
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    send.mutate()
  }
  return (
    <Panel title={t('dev.simulate_sms')}>
      <form onSubmit={onSubmit} className="space-y-3">
        <label className="block">
          <span className="mb-1 block text-sm text-slate-600">{t('dev.phone')}</span>
          <input className={inputCls} inputMode="tel" autoComplete="off" placeholder="01XXXXXXXXX"
                 value={phone} onChange={(e) => setPhone(e.target.value)} required />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm text-slate-600">{t('dev.message')}</span>
          <input className={inputCls} value={message} onChange={(e) => setMessage(e.target.value)} required />
        </label>
        <button type="submit" className={buttonCls} disabled={send.isPending}>{t('dev.send')}</button>
        {send.isSuccess && (
          <p className="rounded-lg bg-emerald-50 p-2 text-sm" aria-live="polite">
            <span className="font-semibold">{t('dev.reply')}:</span> {send.data.reply}
          </p>
        )}
        {send.isError && <p className="text-sm text-red-700" role="alert">{errorText(send.error)}</p>}
      </form>
    </Panel>
  )
}

function SimulateSubscription() {
  const { t } = useTranslation()
  const errorText = useErrorText()
  const [phone, setPhone] = useState('')
  const [status, setStatus] = useState<SubscriptionStatus>('REGISTERED')
  const notify = useMutation({ mutationFn: () => devSubscriptionNotify(phone, status) })
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    notify.mutate()
  }
  return (
    <Panel title={t('dev.simulate_subscription')}>
      <form onSubmit={onSubmit} className="space-y-3">
        <label className="block">
          <span className="mb-1 block text-sm text-slate-600">{t('dev.owner_phone')}</span>
          <input className={inputCls} inputMode="tel" autoComplete="off" placeholder="01XXXXXXXXX"
                 value={phone} onChange={(e) => setPhone(e.target.value)} required />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm text-slate-600">{t('dev.status')}</span>
          <select className={inputCls} value={status} onChange={(e) => setStatus(e.target.value as SubscriptionStatus)}>
            {(['REGISTERED', 'UNREGISTERED', 'PENDING'] as const).map((s) => (
              <option key={s} value={s}>{t(`plan.status.${s}`)} ({s})</option>
            ))}
          </select>
        </label>
        <button type="submit" className={buttonCls} disabled={notify.isPending}>{t('dev.send')}</button>
        {notify.isSuccess && (
          <p className="rounded-lg bg-emerald-50 p-2 text-sm" aria-live="polite">
            {t('dev.notify_done', { status: notify.data.status })}
          </p>
        )}
        {notify.isError && <p className="text-sm text-red-700" role="alert">{errorText(notify.error)}</p>}
      </form>
    </Panel>
  )
}

function RunJobs() {
  const { t, i18n } = useTranslation()
  const errorText = useErrorText()
  const qc = useQueryClient()
  const run = useMutation({
    mutationFn: devRunJobs,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dev-sms'] }),
  })
  const entries = run.data ? Object.entries(run.data) : []
  return (
    <Panel title={t('dev.run_jobs')}>
      <button type="button" className={buttonCls} disabled={run.isPending} onClick={() => run.mutate()}>
        {t('dev.run_jobs_button')}
      </button>
      {run.isSuccess && (
        <div className="mt-3 text-sm" aria-live="polite">
          {entries.length === 0 ? (
            <p className="text-slate-600">{t('dev.no_jobs')}</p>
          ) : (
            <ul className="space-y-1 font-mono">
              {entries.map(([name, count]) => (
                <li key={name}>{name}: {count.toLocaleString(i18n.language === 'bn' ? 'bn-BD' : 'en-BD')}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {run.isError && <p className="mt-3 text-sm text-red-700" role="alert">{errorText(run.error)}</p>}
    </Panel>
  )
}

export default function SmsInbox() {
  const { t } = useTranslation()
  const errorText = useErrorText()
  const [phone, setPhone] = useState('')
  const filter = phone.trim()
  const sms = useQuery({
    queryKey: ['dev-sms', filter],
    queryFn: () => devSms(filter || undefined),
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
  })

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-10 flex h-14 items-center gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
        <Link to="/" className="truncate text-lg font-bold text-emerald-700">{t('app.name')}</Link>
        <span className="hidden text-sm text-slate-500 sm:inline">/ {t('dev.sms_title')}</span>
        <div className="ml-auto"><LanguageToggle /></div>
      </header>

      <main className="mx-auto grid w-full max-w-6xl gap-4 p-4 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <div className="space-y-4">
          <SimulateSms />
          <SimulateSubscription />
          <RunJobs />
        </div>

        <section className="min-w-0 space-y-3">
          <div>
            <h1 className="text-xl font-bold text-emerald-800">{t('dev.sms_title')}</h1>
            <p className="text-sm text-slate-600">{t('dev.sms_subtitle')}</p>
          </div>
          <label className="block">
            <span className="sr-only">{t('dev.filter_phone')}</span>
            <input className={inputCls} inputMode="tel" placeholder={t('dev.filter_phone')}
                   value={phone} onChange={(e) => setPhone(e.target.value)} />
          </label>
          {sms.isPending && <p className="text-slate-500">{t('common.loading')}</p>}
          {sms.isError && <p className="text-red-700" role="alert">{errorText(sms.error)}</p>}
          {sms.data && sms.data.results.length === 0 && (
            <p className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-slate-500">
              {t('dev.empty')}
            </p>
          )}
          {sms.data && sms.data.results.length > 0 && (
            <ul className="space-y-2">
              {sms.data.results.map((m) => <MessageCard key={m.id} m={m} />)}
            </ul>
          )}
        </section>
      </main>
    </div>
  )
}

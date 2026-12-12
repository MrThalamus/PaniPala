import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Live } from '../api/types.ts'
import { clock, duration } from '../i18n/format.ts'

/** Run time that keeps ticking between polls (and offline), based on the last server snapshot. */
export function useTicking(live: Live | undefined, fetchedAt: number) {
  const [now, setNow] = useState(() => Date.now())
  const active = live?.status === 'running' || live?.status === 'paused'
  useEffect(() => {
    if (!active) return
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [active])
  const elapsed = live && active ? Math.max(0, (now - fetchedAt) / 1000) : 0
  return {
    run: (live?.run_seconds ?? 0) + (live?.status === 'running' ? elapsed : 0),
    pause: (live?.current_pause_seconds ?? 0) + (live?.status === 'paused' ? elapsed : 0),
    overrun: live && live.overrun_seconds > 0 ? live.overrun_seconds + elapsed : 0,
  }
}

export default function TurnTimer({ live, fetchedAt, size = 'lg' }: { live: Live; fetchedAt: number; size?: 'lg' | 'md' }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { run, pause } = useTicking(live, fetchedAt)
  const tone = live.status === 'running' ? 'text-blue-700' : live.status === 'paused' ? 'text-orange-600' : 'text-slate-700'
  return (
    <div className="text-center">
      <p className="text-sm font-semibold uppercase tracking-wide text-slate-500" aria-live="polite">
        {t(`live.status.${live.status}`)}
      </p>
      <p className={`font-mono font-bold tabular-nums ${tone} ${size === 'lg' ? 'text-5xl sm:text-6xl' : 'text-3xl'}`}
         aria-label={t('live.run_time', { time: duration(run, lang) })}>
        {clock(run, lang)}
      </p>
      <p className="mt-1 text-sm text-slate-600">{t('live.run_label')}</p>
      {live.status === 'paused' && (
        <p className="mt-2 font-semibold text-orange-700">{t('live.paused_for', { time: clock(pause, lang) })}</p>
      )}
    </div>
  )
}

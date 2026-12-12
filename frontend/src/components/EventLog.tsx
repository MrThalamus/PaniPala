import { useTranslation } from 'react-i18next'
import type { TurnEvent } from '../api/types.ts'
import { timeOf } from '../i18n/format.ts'
import Badge from './ui/Badge.tsx'

const DOT: Record<string, string> = {
  start: 'bg-blue-600', pause: 'bg-orange-500', resume: 'bg-blue-600', stop: 'bg-slate-600',
}

/** Timestamped start/pause/resume/stop list, visible to both sides (R4). */
export default function EventLog({ events }: { events: TurnEvent[] }) {
  const { t, i18n } = useTranslation()
  if (events.length === 0) return <p className="text-slate-500">{t('live.no_events')}</p>
  return (
    <ol className="space-y-2">
      {events.map((e) => (
        <li key={e.id} className="flex gap-3">
          <span className={`mt-1.5 h-3 w-3 shrink-0 rounded-full ${DOT[e.type] ?? 'bg-slate-400'}`} aria-hidden="true" />
          <div className="min-w-0 flex-1">
            <p>
              <span className="font-mono font-semibold">{timeOf(e.effective_time, i18n.language)}</span>{' '}
              {t(`event.${e.type}`)}
              {e.reason && <> — {t(`reason.${e.reason}`)}</>}
            </p>
            <div className="mt-0.5 flex flex-wrap gap-1.5">
              {e.source !== 'app' && <Badge tone="slate">{t(`source.${e.source}`)}</Badge>}
              {e.clock_flag && <Badge tone="amber">{t('live.clock_flag')}</Badge>}
              {e.note && <span className="text-sm text-slate-600">{e.note}</span>}
            </div>
          </div>
        </li>
      ))}
    </ol>
  )
}

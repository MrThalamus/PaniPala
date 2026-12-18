import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { duration } from '../i18n/format.ts'
import Card from './ui/Card.tsx'

/** Per-bigha turns leave a run record instead of a bill (docs/BIGHA_MODE.md R13 "run record evidence"). */
export default function RunRecord({ runSeconds, pausedSeconds, seasonHref }: {
  runSeconds: number | null
  pausedSeconds: number | null
  seasonHref?: string
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  return (
    <Card title={t('season.run_record')} className="border-emerald-200">
      <dl className="grid grid-cols-2 gap-2 text-center">
        <div className="rounded-lg bg-emerald-50 p-3">
          <dt className="text-sm text-slate-600">{t('season.water_ran')}</dt>
          <dd className="text-xl font-bold text-emerald-800">{duration(runSeconds ?? 0, lang)}</dd>
        </div>
        <div className="rounded-lg bg-orange-50 p-3">
          <dt className="text-sm text-slate-600">{t('season.paused')}</dt>
          <dd className="text-xl font-bold text-orange-800">{duration(pausedSeconds ?? 0, lang)}</dd>
        </div>
      </dl>
      {seasonHref && (
        <Link to={seasonHref} className="mt-2 inline-flex min-h-11 items-center font-semibold text-emerald-700">
          {t('season.open_plan')} →
        </Link>
      )}
    </Card>
  )
}

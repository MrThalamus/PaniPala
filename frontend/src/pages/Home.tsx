import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../api/client.ts'
import type { Health } from '../api/types.ts'

// Phase 0 placeholder home: shows backend health. Replaced by role homes in Phase 3.
export default function Home() {
  const { t } = useTranslation()
  const health = useQuery({ queryKey: ['health'], queryFn: () => apiFetch<Health>('health/') })

  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-emerald-800">{t('app.name')}</h1>
        <p className="text-slate-600">{t('app.tagline')}</p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">{t('common.server')}</h2>
        {health.isPending && <p className="text-slate-500">{t('common.loading')}</p>}
        {health.isError && (
          <div className="space-y-2">
            <p className="text-red-700">{t('common.server_down')}</p>
            <button
              type="button"
              onClick={() => health.refetch()}
              className="min-h-11 rounded-lg bg-emerald-700 px-4 font-semibold text-white hover:bg-emerald-800"
            >
              {t('common.retry')}
            </button>
          </div>
        )}
        {health.data && (
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            <dt className="text-slate-500">{t('common.server')}</dt>
            <dd className="font-medium text-emerald-700">{t('common.server_ok')}</dd>
            <dt className="text-slate-500">{t('common.applink_mode')}</dt>
            <dd className="font-mono font-semibold">{health.data.applink_mode}</dd>
            <dt className="text-slate-500">{t('common.server_time')}</dt>
            <dd className="break-all font-mono text-sm">{health.data.time}</dd>
          </dl>
        )}
      </div>
    </section>
  )
}

import { useTranslation } from 'react-i18next'

/** Placeholder cards shown while a list loads (keeps the layout stable, no spinner jump). */
export default function SkeletonList({ rows = 3 }: { rows?: number }) {
  const { t } = useTranslation()
  return (
    <div role="status" aria-live="polite" className="space-y-3">
      <span className="sr-only">{t('common.loading')}</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} aria-hidden="true" className="animate-pulse rounded-xl border border-slate-200 bg-white p-4">
          <div className="mb-3 h-4 w-2/5 rounded bg-slate-200" />
          <div className="mb-2 h-3 w-4/5 rounded bg-slate-100" />
          <div className="h-3 w-3/5 rounded bg-slate-100" />
        </div>
      ))}
    </div>
  )
}

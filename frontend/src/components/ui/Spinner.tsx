import { useTranslation } from 'react-i18next'

export default function Spinner({ label }: { label?: string }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-center justify-center py-8" role="status" aria-live="polite">
      <span className="h-7 w-7 animate-spin rounded-full border-4 border-emerald-200 border-t-emerald-700" />
      <span className="sr-only">{label ?? t('common.loading')}</span>
    </div>
  )
}

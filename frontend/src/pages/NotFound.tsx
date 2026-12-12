import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

export default function NotFound() {
  const { t } = useTranslation()
  return (
    <section className="space-y-3 py-10 text-center">
      <h1 className="text-xl font-semibold">{t('common.not_found')}</h1>
      <Link to="/" className="inline-flex min-h-11 items-center font-semibold text-emerald-700 underline">
        {t('common.go_home')}
      </Link>
    </section>
  )
}

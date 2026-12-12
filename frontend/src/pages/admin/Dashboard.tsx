import { useTranslation } from 'react-i18next'
import { useAuth } from '../../auth/AuthContext.tsx'

// Placeholder (Phase 3). Stats come in Phase 8.
export default function AdminDashboard() {
  const { t } = useTranslation()
  const { user } = useAuth()
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('home.welcome', { name: user?.name })}</h1>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="font-semibold">{t('role.admin')}</p>
        <p className="mt-1 text-slate-600">{t('home.admin_intro')}</p>
        <a href={`${import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'}/admin/`}
           className="mt-3 inline-flex min-h-11 items-center font-semibold text-emerald-700 underline-offset-4 hover:underline"
           target="_blank" rel="noreferrer">
          {t('home.django_admin')}
        </a>
      </div>
    </section>
  )
}

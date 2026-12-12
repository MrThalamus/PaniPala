import { useTranslation } from 'react-i18next'
import { useAuth } from '../../auth/AuthContext.tsx'

// Placeholder (Phase 3). The real farmer dashboard comes in Phase 8.
export default function FarmerHome() {
  const { t } = useTranslation()
  const { user } = useAuth()
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('home.welcome', { name: user?.name })}</h1>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="font-semibold">{t('role.farmer')}</p>
        <p className="mt-1 text-slate-600">{t('home.farmer_intro')}</p>
      </div>
    </section>
  )
}

import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import type { User } from '../../api/types.ts'
import LanguageToggle from '../LanguageToggle.tsx'
import { icons } from './navItems.tsx'

const iconBtn =
  'inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg text-slate-600 hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600'

export default function TopBar({ user }: { user: User }) {
  const { t } = useTranslation()
  return (
    <header className="sticky top-0 z-10 flex h-14 items-center gap-2 border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
      <p className="min-w-0 flex-1 truncate text-lg font-bold text-emerald-700 md:invisible">{t('app.name')}</p>
      <LanguageToggle />
      {user.role !== 'admin' && (
        <Link to="/notifications" className={iconBtn} aria-label={t('nav.notifications')} title={t('nav.notifications')}>
          {icons.bell}
        </Link>
      )}
      {user.role === 'admin' && (
        <Link to="/settings" className={`${iconBtn} md:hidden`} aria-label={t('nav.settings')} title={t('nav.settings')}>
          {icons.settings}
        </Link>
      )}
    </header>
  )
}

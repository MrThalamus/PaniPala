import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { listNotifications } from '../../api/endpoints.ts'
import type { User } from '../../api/types.ts'
import { num } from '../../i18n/format.ts'
import LanguageToggle from '../LanguageToggle.tsx'
import Logo from '../Logo.tsx'
import { icons } from './navItems.tsx'

const iconBtn =
  'relative inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg text-slate-600 hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600'

function NotificationBell() {
  const { t, i18n } = useTranslation()
  const notes = useQuery({
    queryKey: ['notifications'],
    queryFn: listNotifications,
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
  })
  const unread = notes.data?.results.filter((n) => !n.read_at).length ?? 0
  const label = unread > 0 ? t('notifications.bell_unread', { count: unread, n: num(unread, i18n.language) }) : t('nav.notifications')
  return (
    <Link to="/notifications" className={iconBtn} aria-label={label} title={label}>
      {icons.bell}
      {unread > 0 && (
        <span aria-hidden="true"
              className="absolute top-1 right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1 text-xs font-bold text-white">
          {unread > 9 ? '9+' : num(unread, i18n.language)}
        </span>
      )}
    </Link>
  )
}

export default function TopBar({ user }: { user: User }) {
  const { t } = useTranslation()
  return (
    <header className="sticky top-0 z-10 flex h-14 items-center gap-2 border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
      <p className="flex min-w-0 flex-1 items-center gap-2 text-lg font-bold text-emerald-700 md:invisible"><Logo /><span className="truncate">{t('app.name')}</span></p>
      <LanguageToggle />
      {user.role !== 'admin' && <NotificationBell />}
      {user.role === 'admin' && (
        <Link to="/settings" className={`${iconBtn} md:hidden`} aria-label={t('nav.settings')} title={t('nav.settings')}>
          {icons.settings}
        </Link>
      )}
    </header>
  )
}

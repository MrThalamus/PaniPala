import { useTranslation } from 'react-i18next'
import { NavLink } from 'react-router-dom'
import type { User } from '../../api/types.ts'
import Logo from '../Logo.tsx'
import type { NavConfig } from './navItems.tsx'

export default function Sidebar({ nav, user }: { nav: NavConfig; user: User }) {
  const { t } = useTranslation()
  const items = [...nav.bottom, ...nav.more]
  return (
    <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
      <div className="px-5 py-5">
        <p className="flex items-center gap-2 text-xl font-bold text-emerald-700"><Logo className="h-9 w-9" />{t('app.name')}</p>
        <p className="text-sm text-slate-500">{t('app.tagline')}</p>
      </div>
      <nav aria-label={t('nav.main')} className="flex-1 overflow-y-auto px-3">
        <ul className="space-y-1">
          {items.map((item) => (
            <li key={item.to}>
              <NavLink to={item.to} end={item.end}
                       className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-lg px-3 ${
                         isActive ? 'bg-emerald-50 font-semibold text-emerald-800' : 'text-slate-700 hover:bg-slate-100'}`}>
                {item.icon}
                <span>{t(item.labelKey)}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="border-t border-slate-200 px-5 py-4 text-sm">
        <p className="truncate font-semibold">{user.name}</p>
        <p className="text-slate-500">{t(`role.${user.role}`)}</p>
      </div>
    </aside>
  )
}

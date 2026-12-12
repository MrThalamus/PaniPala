import { useTranslation } from 'react-i18next'
import { NavLink } from 'react-router-dom'
import { sidebarItems } from './navItems.tsx'

export default function Sidebar() {
  const { t } = useTranslation()
  return (
    <aside className="hidden w-60 shrink-0 border-r border-slate-200 bg-white md:flex md:flex-col">
      <div className="px-5 py-5">
        <p className="text-xl font-bold text-emerald-700">{t('app.name')}</p>
        <p className="text-sm text-slate-500">{t('app.tagline')}</p>
      </div>
      <nav aria-label={t('nav.main')} className="flex-1 px-3">
        <ul className="space-y-1">
          {sidebarItems.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex min-h-11 items-center gap-3 rounded-lg px-3 ${
                    isActive ? 'bg-emerald-50 font-semibold text-emerald-800' : 'text-slate-700 hover:bg-slate-100'
                  }`
                }
              >
                {item.icon}
                <span>{t(item.labelKey)}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </aside>
  )
}

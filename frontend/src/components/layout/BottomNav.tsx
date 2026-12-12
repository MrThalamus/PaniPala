import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, useLocation } from 'react-router-dom'
import type { NavConfig } from './navItems.tsx'
import { hasMoreButton, icons } from './navItems.tsx'

const itemCls = (active: boolean) =>
  `flex min-h-14 w-full flex-col items-center justify-center gap-0.5 px-1 text-xs ${
    active ? 'font-semibold text-emerald-700' : 'text-slate-500'
  }`

export default function BottomNav({ nav }: { nav: NavConfig }) {
  const { t } = useTranslation()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const showMore = hasMoreButton(nav)
  const moreActive = nav.more.some((i) => pathname.startsWith(i.to))

  useEffect(() => setOpen(false), [pathname])

  return (
    <>
      {open && (
        <button type="button" aria-label={t('common.close')} className="fixed inset-0 z-20 bg-slate-900/30 md:hidden"
                onClick={() => setOpen(false)} />
      )}
      {open && (
        <div id="more-menu" className="fixed inset-x-0 bottom-14 z-30 mb-[env(safe-area-inset-bottom)] rounded-t-2xl border-t border-slate-200 bg-white p-2 shadow-lg md:hidden">
          <ul className="grid grid-cols-1 gap-1">
            {nav.more.map((item) => (
              <li key={item.to}>
                <NavLink to={item.to}
                         className={({ isActive }) => `flex min-h-12 items-center gap-3 rounded-lg px-3 ${
                           isActive ? 'bg-emerald-50 font-semibold text-emerald-800' : 'text-slate-700'}`}>
                  {item.icon}
                  <span>{t(item.labelKey)}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      )}
      <nav aria-label={t('nav.main')}
           className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
        <ul className="flex">
          {nav.bottom.map((item) => (
            <li key={item.to} className="min-w-0 flex-1">
              <NavLink to={item.to} end={item.end} className={({ isActive }) => itemCls(isActive)}>
                {item.icon}
                <span className="max-w-full truncate">{t(item.labelKey)}</span>
              </NavLink>
            </li>
          ))}
          {showMore && (
            <li className="min-w-0 flex-1">
              <button type="button" className={itemCls(moreActive || open)} aria-expanded={open}
                      aria-controls="more-menu" onClick={() => setOpen((v) => !v)}>
                {icons.more}
                <span className="max-w-full truncate">{t('nav.more')}</span>
              </button>
            </li>
          )}
        </ul>
      </nav>
    </>
  )
}

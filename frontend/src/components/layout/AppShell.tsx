import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext.tsx'
import BottomNav from './BottomNav.tsx'
import Sidebar from './Sidebar.tsx'
import TopBar from './TopBar.tsx'
import { navFor } from './navItems.tsx'

/** Logged-in layout: bottom nav below md (768px), left sidebar from md up (MASTER_PROMPT 10.2). */
export default function AppShell() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)

  // Screen readers: move focus to the new page's content after navigation (not on first load).
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    main.current?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [pathname])

  if (!user) return null // RequireRole wraps this route
  const nav = navFor(user.role)
  return (
    <div className="flex min-h-dvh">
      <a href="#main" className="sr-only z-50 rounded-lg bg-emerald-700 px-4 py-3 font-semibold text-white focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        {t('common.skip_to_content')}
      </a>
      <Sidebar nav={nav} user={user} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar user={user} />
        <main id="main" ref={main} tabIndex={-1} className="mx-auto w-full max-w-5xl flex-1 px-4 pt-4 pb-24 outline-none md:pb-8">
          <Outlet />
        </main>
      </div>
      <BottomNav nav={nav} />
    </div>
  )
}

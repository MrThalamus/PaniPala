import { Outlet } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext.tsx'
import BottomNav from './BottomNav.tsx'
import Sidebar from './Sidebar.tsx'
import TopBar from './TopBar.tsx'
import { navFor } from './navItems.tsx'

/** Logged-in layout: bottom nav below md (768px), left sidebar from md up (MASTER_PROMPT 10.2). */
export default function AppShell() {
  const { user } = useAuth()
  if (!user) return null // RequireRole wraps this route
  const nav = navFor(user.role)
  return (
    <div className="flex min-h-dvh">
      <Sidebar nav={nav} user={user} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar user={user} />
        <main className="mx-auto w-full max-w-5xl flex-1 px-4 pt-4 pb-24 md:pb-8">
          <Outlet />
        </main>
      </div>
      <BottomNav nav={nav} />
    </div>
  )
}

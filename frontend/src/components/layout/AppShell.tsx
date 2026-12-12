import { Outlet } from 'react-router-dom'
import BottomNav from './BottomNav.tsx'
import Sidebar from './Sidebar.tsx'
import TopBar from './TopBar.tsx'

/** Bottom nav below md (768px), left sidebar from md up (MASTER_PROMPT 10.2). */
export default function AppShell() {
  return (
    <div className="flex min-h-dvh">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <main className="mx-auto w-full max-w-5xl flex-1 px-4 pt-4 pb-24 md:pb-8">
          <Outlet />
        </main>
      </div>
      <BottomNav />
    </div>
  )
}

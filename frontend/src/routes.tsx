import { Route, Routes } from 'react-router-dom'
import AppShell from './components/layout/AppShell.tsx'
import Home from './pages/Home.tsx'
import NotFound from './pages/NotFound.tsx'
import SmsInbox from './pages/dev/SmsInbox.tsx'

const DEV_TOOLS = import.meta.env.VITE_DEV_TOOLS === '1'

// Role routes (/f, /o, /admin) arrive in Phase 3.
export default function AppRoutes() {
  return (
    <Routes>
      {DEV_TOOLS && <Route path="/dev/sms" element={<SmsInbox />} />}
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

import { Route, Routes } from 'react-router-dom'
import AppShell from './components/layout/AppShell.tsx'
import Home from './pages/Home.tsx'
import NotFound from './pages/NotFound.tsx'

// Phase 0: placeholder routes. Role routes (/f, /o, /admin) arrive in Phase 3.
export default function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

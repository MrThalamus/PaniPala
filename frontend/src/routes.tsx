import { useQuery } from '@tanstack/react-query'
import { Navigate, Route, Routes } from 'react-router-dom'
import { listPumps } from './api/endpoints.ts'
import Spinner from './components/ui/Spinner.tsx'
import Notifications from './pages/Notifications.tsx'
import Rules from './pages/Rules.tsx'
import Book from './pages/farmer/Book.tsx'
import BookingDetail from './pages/farmer/BookingDetail.tsx'
import Bookings from './pages/farmer/Bookings.tsx'
import Plots from './pages/farmer/Plots.tsx'
import FarmerBillDetail from './pages/farmer/BillDetail.tsx'
import FarmerBills from './pages/farmer/Bills.tsx'
import FarmerLedger from './pages/farmer/Ledger.tsx'
import OwnerBillDetail from './pages/owner/BillDetail.tsx'
import OwnerBills from './pages/owner/Bills.tsx'
import Dues from './pages/owner/Dues.tsx'
import Inbox from './pages/owner/Inbox.tsx'
import Payments from './pages/owner/Payments.tsx'
import Subscription from './pages/owner/Subscription.tsx'
import PumpForm from './pages/owner/PumpForm.tsx'
import Today from './pages/owner/Today.tsx'
import TurnControl from './pages/owner/TurnControl.tsx'
import { homeFor, useAuth } from './auth/AuthContext.tsx'
import RequireRole, { FullPageSpinner, PublicOnly } from './auth/RequireRole.tsx'
import AppShell from './components/layout/AppShell.tsx'
import NotFound from './pages/NotFound.tsx'
import Settings from './pages/Settings.tsx'
import AdminAudit from './pages/admin/Audit.tsx'
import AdminDashboard from './pages/admin/Dashboard.tsx'
import AdminPumps from './pages/admin/Pumps.tsx'
import AdminSmsLog from './pages/admin/SmsLog.tsx'
import AdminUsers from './pages/admin/Users.tsx'
import AdminLogin from './pages/auth/AdminLogin.tsx'
import Login from './pages/auth/Login.tsx'
import Otp from './pages/auth/Otp.tsx'
import Register from './pages/auth/Register.tsx'
import SmsInbox from './pages/dev/SmsInbox.tsx'
import FarmerHome from './pages/farmer/Home.tsx'
import OwnerHome from './pages/owner/Home.tsx'

const DEV_TOOLS = import.meta.env.VITE_DEV_TOOLS === '1'

/** Owners without a pump start at the pump form (MASTER_PROMPT 10.1). */
function OwnerHomeGate() {
  const pumps = useQuery({ queryKey: ['pumps'], queryFn: () => listPumps() })
  if (pumps.isPending) return <Spinner />
  if (pumps.data && pumps.data.results.length === 0) return <Navigate to="/o/pumps/new" replace />
  return <OwnerHome />
}

function RootRedirect() {
  const { user, ready } = useAuth()
  if (!ready) return <FullPageSpinner />
  return <Navigate to={user ? homeFor(user.role) : '/login'} replace />
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />
      <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
      <Route path="/otp" element={<PublicOnly><Otp /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />
      <Route path="/admin-login" element={<PublicOnly><AdminLogin /></PublicOnly>} />
      {DEV_TOOLS && <Route path="/dev/sms" element={<SmsInbox />} />}
      <Route path="/rules" element={<Rules />} />

      <Route element={<RequireRole><AppShell /></RequireRole>}>
        <Route path="/f" element={<RequireRole roles={['farmer']} />}>
          <Route index element={<FarmerHome />} />
          <Route path="plots" element={<Plots />} />
          <Route path="book" element={<Book />} />
          <Route path="bookings" element={<Bookings />} />
          <Route path="bookings/:id" element={<BookingDetail />} />
          <Route path="bills" element={<FarmerBills />} />
          <Route path="bills/:id" element={<FarmerBillDetail />} />
          <Route path="ledger" element={<FarmerLedger />} />
        </Route>
        <Route path="/o" element={<RequireRole roles={['owner']} />}>
          <Route index element={<OwnerHomeGate />} />
          <Route path="pumps/new" element={<PumpForm />} />
          <Route path="pumps/:id" element={<PumpForm />} />
          <Route path="inbox" element={<Inbox />} />
          <Route path="today" element={<Today />} />
          <Route path="turn/:id" element={<TurnControl />} />
          <Route path="bills" element={<OwnerBills />} />
          <Route path="bills/:id" element={<OwnerBillDetail />} />
          <Route path="dues" element={<Dues />} />
          <Route path="payments" element={<Payments />} />
          <Route path="subscription" element={<Subscription />} />
        </Route>
        <Route path="/admin" element={<RequireRole roles={['admin']} />}>
          <Route index element={<AdminDashboard />} />
          <Route path="users" element={<AdminUsers />} />
          <Route path="pumps" element={<AdminPumps />} />
          <Route path="sms" element={<AdminSmsLog />} />
          <Route path="audit" element={<AdminAudit />} />
        </Route>
        <Route path="/settings" element={<Settings />} />
        <Route path="/notifications" element={<RequireRole roles={['farmer', 'owner']}><Notifications /></RequireRole>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

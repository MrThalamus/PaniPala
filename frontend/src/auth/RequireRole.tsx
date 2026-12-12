import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import type { Role } from '../api/types.ts'
import { homeFor, useAuth } from './AuthContext.tsx'

export function FullPageSpinner() {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-dvh items-center justify-center" role="status" aria-live="polite">
      <span className="h-8 w-8 animate-spin rounded-full border-4 border-emerald-200 border-t-emerald-700" />
      <span className="sr-only">{t('common.loading')}</span>
    </div>
  )
}

/** Logged-in users with one of `roles` only. Wrong role -> own home; logged out -> /login. */
export default function RequireRole({ roles, children }: { roles?: Role[]; children?: ReactNode }) {
  const { user, ready } = useAuth()
  const location = useLocation()
  if (!ready) return <FullPageSpinner />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return children ? <>{children}</> : <Outlet />
}

/** Public auth pages: logged-in users go to their home. */
export function PublicOnly({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth()
  if (!ready) return <FullPageSpinner />
  if (user) return <Navigate to={homeFor(user.role)} replace />
  return <>{children}</>
}

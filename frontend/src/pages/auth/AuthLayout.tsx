import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import LanguageToggle from '../../components/LanguageToggle.tsx'
import Logo from '../../components/Logo.tsx'

export const inputCls =
  'min-h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-lg focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/30 aria-[invalid=true]:border-red-500'
export const primaryBtn =
  'inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-emerald-700 px-4 text-lg font-semibold text-white hover:bg-emerald-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2 disabled:opacity-60'
export const linkBtn =
  'inline-flex min-h-11 items-center font-semibold text-emerald-700 underline-offset-4 hover:underline disabled:text-slate-400 disabled:no-underline'

export function ErrorText({ children }: { children: ReactNode }) {
  if (!children) return null
  return (
    <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">
      {children}
    </p>
  )
}

export default function AuthLayout({ title, subtitle, children }: { title: string; subtitle?: ReactNode; children: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-dvh flex-col bg-gradient-to-b from-emerald-50 to-slate-50">
      <header className="flex h-14 items-center justify-between px-4">
        <Link
          to="/"
          className="flex min-h-11 items-center gap-2 rounded-lg text-lg font-bold text-emerald-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
        >
          <Logo />
          {t('app.name')}
        </Link>
        <LanguageToggle />
      </header>
      <main className="flex flex-1 items-start justify-center px-4 pt-6 pb-10 sm:items-center sm:pt-0">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          {subtitle && <div className="mt-1 text-slate-600">{subtitle}</div>}
          <div className="mt-6">{children}</div>
        </div>
      </main>
    </div>
  )
}

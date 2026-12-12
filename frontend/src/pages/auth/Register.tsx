import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate } from 'react-router-dom'
import { register } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { Language } from '../../api/types.ts'
import { homeFor, useAuth } from '../../auth/AuthContext.tsx'
import { pendingSignup } from '../../auth/pending.ts'
import { phone as fmtPhone } from '../../i18n/format.ts'
import AuthLayout, { ErrorText, inputCls, primaryBtn } from './AuthLayout.tsx'

type RegisterRole = 'farmer' | 'owner'

const farmerIcon = (
  <svg viewBox="0 0 48 48" className="h-12 w-12" fill="none" stroke="currentColor" strokeWidth={2.5}
       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M24 42V22M24 22c0-8 6-13 14-13 0 8-6 13-14 13zM24 28c0-6-5-10-12-10 0 6 5 10 12 10zM8 42h32" />
  </svg>
)

const ownerIcon = (
  <svg viewBox="0 0 48 48" className="h-12 w-12" fill="none" stroke="currentColor" strokeWidth={2.5}
       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M10 40h20V18H10zM30 24h6a4 4 0 014 4v2M40 30v4M14 18v-6h12v6M20 26v6" />
    <path d="M40 38c-1.5 0-2.5-1.2-2.5-2.5S40 32 40 32s2.5 2.2 2.5 3.5S41.5 38 40 38z" />
  </svg>
)

function RoleCard({ checked, onSelect, icon, title, hint }: {
  checked: boolean; onSelect: () => void; icon: ReactNode; title: string; hint: string
}) {
  return (
    <label className={`flex min-h-36 cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 p-3 text-center transition ${
      checked ? 'border-emerald-600 bg-emerald-50 text-emerald-800' : 'border-slate-200 text-slate-600 hover:border-slate-300'}`}>
      <input type="radio" name="role" className="sr-only" checked={checked} onChange={onSelect} />
      {icon}
      <span className="font-semibold text-slate-900">{title}</span>
      <span className="text-xs leading-snug">{hint}</span>
    </label>
  )
}

export default function Register() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { signIn } = useAuth()
  const pending = pendingSignup.get()
  const [role, setRole] = useState<RegisterRole | null>(null)
  const [name, setName] = useState('')
  const [language, setLanguage] = useState<Language>(i18n.language === 'en' ? 'en' : 'bn')
  const [tried, setTried] = useState(false)

  const save = useMutation({
    mutationFn: () => register({ signup_token: pending!.signup_token, role: role!, name: name.trim(), language }),
    onSuccess: (res) => {
      pendingSignup.clear()
      signIn(res)
      navigate(homeFor(res.user.role), { replace: true })
    },
  })

  if (!pending) return <Navigate to="/login" replace />

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    setTried(true)
    if (role && name.trim()) save.mutate()
  }

  const chooseLanguage = (lng: Language) => {
    setLanguage(lng)
    i18n.changeLanguage(lng)
  }

  return (
    <AuthLayout title={t('auth.register_title')} subtitle={t('auth.register_subtitle', { phone: fmtPhone(pending.phone, i18n.language) })}>
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        <fieldset>
          <legend className="mb-2 font-medium">{t('auth.choose_role')}</legend>
          <div className="grid grid-cols-2 gap-3">
            <RoleCard checked={role === 'farmer'} onSelect={() => setRole('farmer')} icon={farmerIcon}
                      title={t('role.farmer')} hint={t('auth.role_farmer_hint')} />
            <RoleCard checked={role === 'owner'} onSelect={() => setRole('owner')} icon={ownerIcon}
                      title={t('role.owner')} hint={t('auth.role_owner_hint')} />
          </div>
          {tried && !role && <p className="mt-2 text-sm text-red-700">{t('auth.role_required')}</p>}
          <p className="mt-2 text-xs text-slate-500">{t('auth.role_once')}</p>
        </fieldset>

        <label className="block">
          <span className="mb-1 block font-medium">{t('auth.name_label')}</span>
          <input className={inputCls} value={name} maxLength={80} autoComplete="name"
                 onChange={(e) => setName(e.target.value)} aria-invalid={tried && !name.trim()} />
          {tried && !name.trim() && <span className="mt-1 block text-sm text-red-700">{t('auth.name_required')}</span>}
        </label>

        <fieldset>
          <legend className="mb-2 font-medium">{t('common.language')}</legend>
          <div className="grid grid-cols-2 gap-3">
            {(['bn', 'en'] as const).map((lng) => (
              <button key={lng} type="button" onClick={() => chooseLanguage(lng)} aria-pressed={language === lng}
                      className={`min-h-12 rounded-xl border-2 font-semibold ${
                        language === lng ? 'border-emerald-600 bg-emerald-50 text-emerald-800' : 'border-slate-200 text-slate-700'}`}>
                {lng === 'bn' ? 'বাংলা' : 'English'}
              </button>
            ))}
          </div>
        </fieldset>

        <ErrorText>{save.isError ? errorMessage(t, save.error) : null}</ErrorText>
        <button type="submit" className={primaryBtn} disabled={save.isPending}>
          {save.isPending ? t('common.loading') : t('auth.create_account')}
        </button>
      </form>
    </AuthLayout>
  )
}

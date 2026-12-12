import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { adminLogin } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import { useAuth } from '../../auth/AuthContext.tsx'
import AuthLayout, { ErrorText, inputCls, primaryBtn } from './AuthLayout.tsx'

export default function AdminLogin() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { signIn } = useAuth()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')

  const login = useMutation({
    mutationFn: () => adminLogin(phone, password),
    onSuccess: (res) => {
      signIn(res)
      navigate('/admin', { replace: true })
    },
  })

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    login.mutate()
  }

  return (
    <AuthLayout title={t('auth.admin_title')} subtitle={t('auth.admin_subtitle')}>
      <form onSubmit={onSubmit} className="space-y-4">
        <label className="block">
          <span className="mb-1 block font-medium">{t('auth.phone_label')}</span>
          <input className={inputCls} type="tel" inputMode="tel" autoComplete="username" placeholder="01XXXXXXXXX"
                 value={phone} onChange={(e) => setPhone(e.target.value)} required />
        </label>
        <label className="block">
          <span className="mb-1 block font-medium">{t('auth.password_label')}</span>
          <input className={inputCls} type="password" autoComplete="current-password"
                 value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        <ErrorText>{login.isError ? errorMessage(t, login.error) : null}</ErrorText>
        <button type="submit" className={primaryBtn} disabled={login.isPending}>
          {login.isPending ? t('common.loading') : t('auth.log_in')}
        </button>
      </form>
      <p className="mt-6 text-center text-sm">
        <Link to="/login" className="text-slate-500 underline-offset-4 hover:underline">{t('auth.back_to_otp_login')}</Link>
      </p>
    </AuthLayout>
  )
}

import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { otpRequest } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import { pendingOtp } from '../../auth/pending.ts'
import { isBanglalink, normalizePhone } from '../../auth/phone.ts'
import AuthLayout, { ErrorText, inputCls, primaryBtn } from './AuthLayout.tsx'

export default function Login() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [raw, setRaw] = useState(() => {
    const p = pendingOtp.get()
    return p ? `0${p.phone.slice(3)}` : ''
  })
  const [touched, setTouched] = useState(false)
  const phone = normalizePhone(raw)
  const invalid = touched && raw.trim() !== '' && phone === null

  const send = useMutation({
    mutationFn: (p: string) => otpRequest(p),
    onSuccess: (res, p) => {
      pendingOtp.set({ phone: p, request_id: res.request_id, expires_in: res.expires_in, warning: res.warning,
                       sent_at: Date.now() })
      navigate('/otp')
    },
  })

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    setTouched(true)
    if (phone) send.mutate(phone)
  }

  return (
    <AuthLayout title={t('auth.login_title')} subtitle={t('auth.login_subtitle')}>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <label className="block">
          <span className="mb-1 block font-medium">{t('auth.phone_label')}</span>
          <input
            className={inputCls}
            type="tel"
            inputMode="tel"
            autoComplete="tel-national"
            placeholder="01XXXXXXXXX"
            value={raw}
            onChange={(e) => setRaw(e.target.value)}
            onBlur={() => setTouched(true)}
            aria-invalid={invalid}
            aria-describedby="phone-help"
            autoFocus
          />
        </label>
        <p id="phone-help" className="text-sm text-slate-600" aria-live="polite">
          {invalid ? (
            <span className="text-red-700">{t('error.invalid_phone')}</span>
          ) : phone && !isBanglalink(phone) ? (
            <span className="text-amber-800">{t('auth.non_banglalink')}</span>
          ) : (
            t('auth.phone_help')
          )}
        </p>
        <ErrorText>{send.isError ? errorMessage(t, send.error) : null}</ErrorText>
        <button type="submit" className={primaryBtn} disabled={send.isPending}>
          {send.isPending ? t('common.loading') : t('auth.send_code')}
        </button>
      </form>
      <p className="mt-6 text-center text-sm">
        <Link to="/admin-login" className="text-slate-500 underline-offset-4 hover:underline">{t('auth.admin_login_link')}</Link>
      </p>
    </AuthLayout>
  )
}

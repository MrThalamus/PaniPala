import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ClipboardEvent, type FormEvent, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { otpRequest, otpVerify } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import { homeFor, useAuth } from '../../auth/AuthContext.tsx'
import { pendingOtp, pendingSignup } from '../../auth/pending.ts'
import { asciiDigits } from '../../auth/phone.ts'
import { num, phone as fmtPhone } from '../../i18n/format.ts'
import AuthLayout, { ErrorText, linkBtn, primaryBtn } from './AuthLayout.tsx'

const LENGTH = 5 // Applink sends 5-digit codes (seen in live mode); the mock code matches
const RESEND_AFTER = 60
const DEV_TOOLS = import.meta.env.VITE_DEV_TOOLS === '1'

function useSecondsLeft(sentAt: number) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [])
  return Math.max(0, RESEND_AFTER - Math.floor((now - sentAt) / 1000))
}

export default function Otp() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { signIn } = useAuth()
  const [pending, setPending] = useState(() => pendingOtp.get())
  const [digits, setDigits] = useState<string[]>(() => Array(LENGTH).fill(''))
  const inputs = useRef<(HTMLInputElement | null)[]>([])
  const secondsLeft = useSecondsLeft(pending?.sent_at ?? 0)

  const verify = useMutation({
    mutationFn: (code: string) => otpVerify(pending!.request_id, code),
    onSuccess: (res) => {
      pendingOtp.clear()
      if (res.is_new) {
        pendingSignup.set({ phone: pending!.phone, signup_token: res.signup_token })
        navigate('/register', { replace: true })
      } else {
        signIn(res)
        navigate(homeFor(res.user.role), { replace: true })
      }
    },
    onError: () => {
      setDigits(Array(LENGTH).fill(''))
      inputs.current[0]?.focus()
    },
  })

  const resend = useMutation({
    mutationFn: () => otpRequest(pending!.phone),
    onSuccess: (res) => {
      const next = { ...pending!, request_id: res.request_id, expires_in: res.expires_in, warning: res.warning,
                     sent_at: Date.now() }
      pendingOtp.set(next)
      setPending(next)
      verify.reset()
      setDigits(Array(LENGTH).fill(''))
      inputs.current[0]?.focus()
    },
  })

  if (!pending) return <Navigate to="/login" replace />

  const submit = (code: string) => {
    if (code.length === LENGTH && !verify.isPending) verify.mutate(code)
  }

  const setFrom = (index: number, value: string) => {
    const clean = asciiDigits(value).replace(/\D/g, '')
    if (!clean) {
      setDigits((d) => d.map((x, i) => (i === index ? '' : x)))
      return
    }
    const next = [...digits]
    for (let k = 0; k < clean.length && index + k < LENGTH; k++) next[index + k] = clean[k]
    setDigits(next)
    const focusAt = Math.min(index + clean.length, LENGTH - 1)
    inputs.current[focusAt]?.focus()
    submit(next.join(''))
  }

  const onKeyDown = (index: number, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace' && !digits[index] && index > 0) inputs.current[index - 1]?.focus()
    if (e.key === 'ArrowLeft' && index > 0) inputs.current[index - 1]?.focus()
    if (e.key === 'ArrowRight' && index < LENGTH - 1) inputs.current[index + 1]?.focus()
  }

  const onPaste = (index: number, e: ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault()
    setFrom(index, e.clipboardData.getData('text'))
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    submit(digits.join(''))
  }

  const subtitle = (
    <>
      {t('auth.code_sent_to', { phone: fmtPhone(pending.phone, i18n.language) })}{' '}
      <Link to="/login" className="font-semibold text-emerald-700 underline-offset-4 hover:underline">
        {t('auth.change_number')}
      </Link>
    </>
  )

  return (
    <AuthLayout title={t('auth.otp_title')} subtitle={subtitle}>
      <form onSubmit={onSubmit} className="space-y-5">
        <fieldset>
          <legend className="sr-only">{t('auth.otp_label')}</legend>
          <div className="flex justify-between gap-2" dir="ltr">
            {digits.map((d, i) => (
              <input
                key={i}
                ref={(el) => { inputs.current[i] = el }}
                className="h-14 w-full min-w-0 rounded-xl border border-slate-300 text-center text-2xl font-semibold focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/30"
                inputMode="numeric"
                autoComplete={i === 0 ? 'one-time-code' : 'off'}
                maxLength={LENGTH}
                value={d}
                aria-label={t('auth.otp_digit', { n: i + 1 })}
                onChange={(e) => setFrom(i, e.target.value)}
                onKeyDown={(e) => onKeyDown(i, e)}
                onPaste={(e) => onPaste(i, e)}
                onFocus={(e) => e.target.select()}
                autoFocus={i === 0}
              />
            ))}
          </div>
        </fieldset>

        {DEV_TOOLS && (
          <p className="rounded-lg bg-sky-50 px-3 py-2 text-sm text-sky-900">{t('auth.demo_otp', { code: '12345' })}</p>
        )}
        {pending.warning === 'non_banglalink' && (
          <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{t('auth.non_banglalink')}</p>
        )}
        <ErrorText>{verify.isError ? errorMessage(t, verify.error) : resend.isError ? errorMessage(t, resend.error) : null}</ErrorText>

        <button type="submit" className={primaryBtn} disabled={verify.isPending || digits.join('').length < LENGTH}>
          {verify.isPending ? t('common.loading') : t('auth.verify')}
        </button>

        <p className="text-center text-sm text-slate-600" aria-live="polite">
          {secondsLeft > 0 ? (
            t('auth.resend_in', { seconds: num(secondsLeft, i18n.language) })
          ) : (
            <button type="button" className={linkBtn} onClick={() => resend.mutate()} disabled={resend.isPending}>
              {t('auth.resend')}
            </button>
          )}
        </p>
      </form>
    </AuthLayout>
  )
}

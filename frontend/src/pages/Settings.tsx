import { useMutation, useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { health, patchMe } from '../api/endpoints.ts'
import { errorMessage } from '../api/errors.ts'
import type { Language } from '../api/types.ts'
import { useAuth } from '../auth/AuthContext.tsx'
import { phone as fmtPhone } from '../i18n/format.ts'

const card = 'rounded-xl border border-slate-200 bg-white p-4 shadow-sm'
const input =
  'min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-base focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/30'
const button = 'min-h-11 rounded-lg bg-emerald-700 px-4 font-semibold text-white hover:bg-emerald-800 disabled:opacity-60'

export default function Settings() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { user, setUser, signOut } = useAuth()
  const [name, setName] = useState(user?.name ?? '')
  const server = useQuery({ queryKey: ['health'], queryFn: health })

  const saveName = useMutation({
    mutationFn: () => patchMe({ name: name.trim() }),
    onSuccess: setUser,
  })

  if (!user) return null

  const onSaveName = (e: FormEvent) => {
    e.preventDefault()
    if (name.trim()) saveName.mutate()
  }

  const logout = () => {
    signOut()
    navigate(user.role === 'admin' ? '/admin-login' : '/login', { replace: true })
  }

  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.settings')}</h1>

      <div className={card}>
        <h2 className="mb-3 font-semibold">{t('settings.profile')}</h2>
        <dl className="mb-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
          <dt className="text-slate-500">{t('settings.phone')}</dt>
          <dd className="font-mono">{fmtPhone(user.phone, i18n.language)}</dd>
          <dt className="text-slate-500">{t('settings.role')}</dt>
          <dd>{t(`role.${user.role}`)}</dd>
        </dl>
        <form onSubmit={onSaveName} className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <label className="block flex-1">
            <span className="mb-1 block text-sm text-slate-600">{t('auth.name_label')}</span>
            <input className={input} value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
          </label>
          <button type="submit" className={button} disabled={saveName.isPending || !name.trim() || name.trim() === user.name}>
            {t('common.save')}
          </button>
        </form>
        {saveName.isSuccess && <p className="mt-2 text-sm text-emerald-700" aria-live="polite">{t('common.saved')}</p>}
        {saveName.isError && <p className="mt-2 text-sm text-red-700" role="alert">{errorMessage(t, saveName.error)}</p>}
      </div>

      <div className={card}>
        <h2 className="mb-3 font-semibold">{t('common.language')}</h2>
        <div className="grid grid-cols-2 gap-3 sm:max-w-sm">
          {(['bn', 'en'] as Language[]).map((lng) => (
            <button key={lng} type="button" onClick={() => i18n.changeLanguage(lng)} aria-pressed={i18n.language === lng}
                    className={`min-h-11 rounded-lg border-2 font-semibold ${
                      i18n.language === lng ? 'border-emerald-600 bg-emerald-50 text-emerald-800' : 'border-slate-200 text-slate-700'}`}>
              {lng === 'bn' ? 'বাংলা' : 'English'}
            </button>
          ))}
        </div>
      </div>

      <div className={card}>
        <h2 className="mb-2 font-semibold">{t('common.server')}</h2>
        {server.data ? (
          <p className="text-slate-700">{t('common.applink_mode')}: <span className="font-mono font-semibold">{server.data.applink_mode}</span></p>
        ) : server.isError ? (
          <p className="text-red-700">{t('common.server_down')}</p>
        ) : (
          <p className="text-slate-500">{t('common.loading')}</p>
        )}
      </div>

      <button type="button" onClick={logout}
              className="min-h-11 w-full rounded-lg border border-red-200 bg-white px-4 font-semibold text-red-700 hover:bg-red-50 sm:w-auto">
        {t('settings.logout')}
      </button>
    </section>
  )
}

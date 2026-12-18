import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import LanguageToggle from '../components/LanguageToggle.tsx'
import Logo from '../components/Logo.tsx'
import { digits } from '../i18n/format.ts'

const RULES = ['r1', 'r2', 'r3', 'r4', 'r5', 'r6', 'r7', 'r8', 'r9', 'r10', 'r11', 'r12'] as const
const BIGHA_RULES = ['r13', 'r14', 'r15', 'r16', 'r17'] as const // docs/BIGHA_MODE.md

/** "How billing works": fair-billing rules R1–R12 in plain language (public page, linked from bills). */
export default function Rules() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  return (
    <div className="min-h-dvh bg-slate-50">
      <header className="sticky top-0 z-10 flex h-14 items-center gap-2 border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
        <button type="button" onClick={() => (window.history.length > 1 ? navigate(-1) : navigate('/'))}
                className="inline-flex min-h-11 items-center font-semibold text-emerald-700">← {t('rules.back')}</button>
        <span className="flex min-w-0 flex-1 items-center justify-center gap-2 font-bold text-emerald-700"><Logo className="h-7 w-7" /><span className="truncate">{t('app.name')}</span></span>
        <LanguageToggle />
      </header>
      <main className="mx-auto max-w-3xl space-y-4 px-4 py-6">
        <h1 className="text-2xl font-bold text-emerald-800">{t('rules.page_title')}</h1>
        <p className="text-slate-700">{t('rules.intro')}</p>
        <ol className="space-y-3">
          {RULES.map((r, i) => (
            <li key={r} className="flex gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-sm font-bold text-white"
                    aria-hidden="true">
                {digits(String(i + 1), i18n.language)}
              </span>
              <div>
                <h2 className="font-semibold">{t(`rules.${r}_title`)}</h2>
                <p className="mt-1 text-slate-700">{t(`rules.${r}`)}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="text-sm text-slate-600">{t('rules.example')}</p>

        <section className="space-y-3 pt-4" aria-labelledby="bigha-rules">
          <h2 id="bigha-rules" className="text-xl font-bold text-emerald-800">{t('rules.bigha_title')}</h2>
          <p className="text-slate-700">{t('rules.bigha_intro')}</p>
          <ol className="space-y-3">
            {BIGHA_RULES.map((r, i) => (
              <li key={r} className="flex gap-3 rounded-xl border border-emerald-200 bg-white p-4 shadow-sm">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-sm font-bold text-emerald-800"
                      aria-hidden="true">
                  {digits(String(RULES.length + i + 1), i18n.language)}
                </span>
                <div>
                  <h3 className="font-semibold">{t(`rules.${r}_title`)}</h3>
                  <p className="mt-1 text-slate-700">{t(`rules.${r}`)}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="text-sm text-slate-600">{t('rules.bigha_example')}</p>
          <p className="rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900">{t('rules.bigha_compare')}</p>
        </section>
        <Link to="/" className="inline-flex min-h-11 items-center font-semibold text-emerald-700">{t('common.go_home')}</Link>
      </main>
    </div>
  )
}

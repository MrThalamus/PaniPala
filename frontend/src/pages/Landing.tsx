import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import LanguageToggle from '../components/LanguageToggle.tsx'
import Logo from '../components/Logo.tsx'
import { digits, num, taka } from '../i18n/format.ts'

const primaryCta =
  'inline-flex min-h-12 items-center justify-center rounded-xl bg-emerald-700 px-6 text-lg font-semibold text-white shadow-sm hover:bg-emerald-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2'
const secondaryCta =
  'inline-flex min-h-12 items-center justify-center rounded-xl border border-emerald-200 bg-white px-6 text-lg font-semibold text-emerald-800 hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2'
const sectionTitle = 'text-2xl font-bold text-emerald-900 sm:text-3xl'

const svgProps = {
  viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2,
  strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, className: 'h-6 w-6', 'aria-hidden': true,
}

const calendarIcon = (
  <svg {...svgProps}><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 10h18M8 14h3v3H8z" /></svg>
)
const billIcon = (
  <svg {...svgProps}><path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" /><path d="M9 8h6M9 12h6M9 16h3" /></svg>
)
const smsIcon = (
  <svg {...svgProps}><rect x="6" y="2" width="12" height="20" rx="2" /><path d="M9 7h6M9 11h4M11 18h2" /></svg>
)
const farmerIcon = (
  <svg {...svgProps}><path d="M12 21v-9" /><path d="M12 12c0-4 3-7 8-7 0 4-3 7-8 7Z" /><path d="M12 15c0-3-2.5-5.5-7-5.5 0 3 2.5 5.5 7 5.5Z" /></svg>
)
const pumpIcon = (
  <svg {...svgProps}><rect x="3" y="10" width="10" height="10" rx="1.5" /><path d="M13 14h4a3 3 0 0 0 3-3V6" /><path d="M20 6c-1 1.3-1.5 2.2-1.5 3a1.5 1.5 0 0 0 3 0c0-.8-.5-1.7-1.5-3Z" /><path d="M6 10V6h4v4" /></svg>
)
const checkIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round"
       className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg>
)

/** Simple field-and-water drawing for the hero; decorative only. */
function FieldArt() {
  return (
    <svg viewBox="0 0 240 180" className="h-auto w-full max-w-[220px] rounded-3xl md:max-w-xs" aria-hidden="true">
      {/* Gentle loops only when the user has not asked for reduced motion; otherwise the scene is still. */}
      <style>{`
        .fa-glow, .fa-drop, .fa-shine, .fa-hill, .fa-plant { transform-box: fill-box; }
        .fa-glow { transform-origin: center; opacity: 0; }
        .fa-plant { transform-origin: 50% 100%; }
        @media (prefers-reduced-motion: no-preference) {
          .fa-glow { animation: fa-glow 4s ease-out infinite; }
          .fa-drop { animation: fa-bob 3.2s ease-in-out infinite; }
          .fa-shine { animation: fa-shine 3.2s ease-in-out infinite; }
          .fa-hill { animation: fa-breathe 6s ease-in-out infinite; }
          .fa-plant { animation: fa-sway 3s ease-in-out infinite; }
        }
        @keyframes fa-glow { 0% { transform: scale(1); opacity: .55 } 100% { transform: scale(1.6); opacity: 0 } }
        @keyframes fa-bob { 0%, 100% { transform: translateY(0) } 50% { transform: translateY(7px) } }
        @keyframes fa-shine { 0%, 100% { opacity: 1 } 50% { opacity: .4 } }
        @keyframes fa-breathe { 0%, 100% { transform: translateY(0) } 50% { transform: translateY(2.5px) } }
        @keyframes fa-sway { 0%, 100% { transform: rotate(-6deg) } 50% { transform: rotate(6deg) } }
      `}</style>
      <circle className="fa-glow" cx="190" cy="40" r="22" fill="#fde68a" />
      <circle cx="190" cy="40" r="22" fill="#fcd34d" />
      <path className="fa-hill" d="M0 110 Q60 90 120 105 T240 100 V180 H0Z" fill="#a7f3d0" />
      <path className="fa-hill" style={{ animationDelay: '-3s' }} d="M0 130 Q70 112 130 126 T240 122 V180 H0Z" fill="#6ee7b7" />
      <path d="M0 152 Q80 136 140 148 T240 146 V180 H0Z" fill="#34d399" />
      <g stroke="#047857" strokeWidth="3" strokeLinecap="round" fill="none">
        <path className="fa-plant" d="M30 150v-14M30 140l-6-6M30 140l6-6" />
        <path className="fa-plant" style={{ animationDelay: '-0.8s' }} d="M70 146v-14M70 136l-6-6M70 136l6-6" />
        <path className="fa-plant" style={{ animationDelay: '-1.6s' }} d="M110 150v-14M110 140l-6-6M110 140l6-6" />
        <path className="fa-plant" style={{ animationDelay: '-2.3s' }} d="M150 148v-14M150 138l-6-6M150 138l6-6" />
      </g>
      <g className="fa-drop">
        <path d="M92 28c0 0-24 28-24 44a24 24 0 0 0 48 0c0-16-24-44-24-44Z" fill="#0ea5e9" />
        <path className="fa-shine" d="M82 72a10 10 0 0 0 10 10" stroke="#e0f2fe" strokeWidth="4" strokeLinecap="round" fill="none" />
      </g>
    </svg>
  )
}

function Feature({ icon, title, text }: { icon: ReactNode; title: string; text: ReactNode }) {
  return (
    <li className="flex gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-emerald-100 text-emerald-800">
        {icon}
      </span>
      <div>
        <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
        <p className="mt-1 text-slate-700">{text}</p>
      </div>
    </li>
  )
}

function Cmd({ children }: { children: ReactNode }) {
  return <code className="rounded bg-slate-100 px-1.5 py-0.5 font-semibold whitespace-nowrap text-slate-900">{children}</code>
}

function CheckList({ items }: { items: string[] }) {
  return (
    <ul className="mt-4 space-y-3">
      {items.map((item) => (
        <li key={item} className="flex gap-3 text-slate-700">{checkIcon}<span>{item}</span></li>
      ))}
    </ul>
  )
}

const STEPS = ['s1', 's2', 's3', 's4'] as const
const FARMER_POINTS = ['farmer_p1', 'farmer_p2', 'farmer_p3', 'farmer_p4', 'farmer_p5'] as const
const OWNER_POINTS = ['owner_p1', 'owner_p2', 'owner_p3', 'owner_p4'] as const
const SMS_COMMANDS = [
  ['PANI SLOT 12', 'sms_slot'],
  ['PANI BOOK 12 1', 'sms_book'],
  ['PANI STATUS', 'sms_status'],
  ['PANI DUE', 'sms_due'],
  ['PANI HELP', 'sms_help'],
] as const
const FAQ = ['q1', 'q2', 'q3', 'q4'] as const
const OWNER_PLAN_TAKA = 50

/** Public home for logged-out visitors: what PaniPala does and how to start. */
export default function Landing() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const price = taka(OWNER_PLAN_TAKA, lang)
  const minutes = (n: number) => t('landing.minutes', { n: num(n, lang) })

  return (
    <div className="flex min-h-dvh flex-col bg-gradient-to-b from-emerald-50 via-slate-50 to-slate-50">
      <header className="mx-auto flex h-14 w-full max-w-5xl items-center justify-between gap-2 px-4">
        <span className="flex min-w-0 items-center gap-2 text-lg font-bold text-emerald-700">
          <Logo className="h-9 w-9" />
          <span className="truncate">{t('app.name')}</span>
        </span>
        <div className="flex items-center gap-2">
          <Link to="/login" className="inline-flex min-h-11 items-center px-2 font-semibold text-emerald-700 underline-offset-4 hover:underline">
            {t('landing.login')}
          </Link>
          <LanguageToggle />
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="mx-auto grid w-full max-w-5xl items-center gap-8 px-4 pt-6 pb-10 md:grid-cols-2 md:pt-12 md:pb-16">
          <div>
            <h1 className="text-3xl leading-tight font-bold text-emerald-900 sm:text-4xl">{t('landing.hero_title')}</h1>
            <p className="mt-4 text-lg text-slate-700">{t('landing.hero_text')}</p>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row">
              <Link to="/login" className={primaryCta}>{t('landing.cta_start')}</Link>
              <Link to="/rules" className={secondaryCta}>{t('rules.title')}</Link>
            </div>
            <p className="mt-4 text-sm text-slate-600">{t('landing.hero_note')}</p>
          </div>
          <div className="flex justify-center md:justify-end">
            <FieldArt />
          </div>
        </section>

        {/* Three key points */}
        <section aria-labelledby="landing-features" className="mx-auto w-full max-w-5xl px-4">
          <h2 id="landing-features" className="sr-only">{t('landing.features_title')}</h2>
          <ul className="grid gap-4 md:grid-cols-3">
            <Feature icon={calendarIcon} title={t('landing.f_book_title')} text={t('landing.f_book_text')} />
            <Feature icon={billIcon} title={t('landing.f_bill_title')} text={t('landing.f_bill_text')} />
            <Feature icon={smsIcon} title={t('landing.f_sms_title')}
                     text={<>{t('landing.f_sms_text')} <Cmd>PANI HELP</Cmd></>} />
          </ul>
        </section>

        {/* How it works */}
        <section aria-labelledby="landing-steps" className="mt-14 border-y border-slate-200 bg-white py-12">
          <div className="mx-auto w-full max-w-5xl px-4">
            <h2 id="landing-steps" className={sectionTitle}>{t('landing.steps_title')}</h2>
            <ol className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((s, i) => (
                <li key={s} className="flex gap-4 lg:flex-col">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-lg font-bold text-white"
                        aria-hidden="true">
                    {digits(String(i + 1), lang)}
                  </span>
                  <div>
                    <h3 className="text-lg font-semibold text-slate-900">{t(`landing.${s}_title`)}</h3>
                    <p className="mt-1 text-slate-700">{t(`landing.${s}_text`)}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Example bill */}
        <section aria-labelledby="landing-example" className="mx-auto grid w-full max-w-5xl items-center gap-8 px-4 py-14 md:grid-cols-2">
          <div>
            <h2 id="landing-example" className={sectionTitle}>{t('landing.example_title')}</h2>
            <p className="mt-3 text-lg text-slate-700">{t('landing.example_text')}</p>
            <Link to="/rules" className="mt-4 inline-flex min-h-11 items-center font-semibold text-emerald-700 underline-offset-4 hover:underline">
              {t('rules.all_rules')} →
            </Link>
          </div>
          <div className="mx-auto w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-md">
            <div className="flex items-center justify-between border-b border-dashed border-slate-300 pb-3">
              <span className="font-semibold text-slate-900">{t('landing.ex_who')}</span>
              <span className="rounded-full bg-emerald-100 px-3 py-1 text-sm font-semibold text-emerald-800">{t('landing.ex_badge')}</span>
            </div>
            <dl className="mt-3 space-y-3">
              <div className="flex justify-between gap-4">
                <dt className="text-slate-600">{t('landing.ex_ran')}</dt>
                <dd className="font-semibold text-slate-900">{minutes(90)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-600">{t('landing.ex_cut')}</dt>
                <dd className="text-right font-semibold text-amber-700">{minutes(35)} · {taka(0, lang)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-600">{t('landing.ex_rate')}</dt>
                <dd className="font-semibold text-slate-900">{t('landing.per_hour', { price: taka(100, lang) })}</dd>
              </div>
            </dl>
            <p className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-center text-slate-600">
              {digits('90 × 100 ÷ 60', lang)}
            </p>
            <div className="mt-4 flex items-baseline justify-between border-t border-dashed border-slate-300 pt-3">
              <span className="text-lg font-semibold text-slate-900">{t('landing.ex_total')}</span>
              <span className="text-3xl font-bold text-emerald-800">{taka(150, lang)}</span>
            </div>
          </div>
        </section>

        {/* Farmers and owners */}
        <section aria-labelledby="landing-who" className="mx-auto w-full max-w-5xl px-4">
          <h2 id="landing-who" className="sr-only">{t('landing.who_title')}</h2>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-3">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-100 text-emerald-800">{farmerIcon}</span>
                <h3 className="text-xl font-bold text-slate-900">{t('landing.farmer_title')}</h3>
              </div>
              <CheckList items={FARMER_POINTS.map((p) => t(`landing.${p}`))} />
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-3">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-sky-100 text-sky-800">{pumpIcon}</span>
                <h3 className="text-xl font-bold text-slate-900">{t('landing.owner_title')}</h3>
              </div>
              <CheckList items={OWNER_POINTS.map((p) => t(`landing.${p}`))} />
              <p className="mt-5 rounded-xl bg-sky-50 px-4 py-3 text-sky-900">{t('landing.owner_price', { price })}</p>
            </div>
          </div>
        </section>

        {/* SMS */}
        <section aria-labelledby="landing-sms" className="mx-auto grid w-full max-w-5xl gap-8 px-4 py-14 md:grid-cols-2 md:items-center">
          <div>
            <h2 id="landing-sms" className={sectionTitle}>{t('landing.sms_title')}</h2>
            <p className="mt-3 text-lg text-slate-700">{t('landing.sms_text')}</p>
          </div>
          <ul className="divide-y divide-slate-200 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            {SMS_COMMANDS.map(([cmd, key]) => (
              <li key={cmd} className="flex flex-col items-start gap-1 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                <Cmd>{cmd}</Cmd>
                <span className="text-slate-700">{t(`landing.${key}`)}</span>
              </li>
            ))}
          </ul>
        </section>

        {/* FAQ */}
        <section aria-labelledby="landing-faq" className="border-t border-slate-200 bg-white py-12">
          <div className="mx-auto w-full max-w-3xl px-4">
            <h2 id="landing-faq" className={sectionTitle}>{t('landing.faq_title')}</h2>
            <div className="mt-6 space-y-3">
              {FAQ.map((q) => (
                <details key={q} className="group rounded-xl border border-slate-200 bg-slate-50 open:bg-white">
                  <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-4 px-4 py-3 font-semibold text-slate-900">
                    {t(`landing.${q}`)}
                    <span className="text-xl text-emerald-700 transition-transform group-open:rotate-45" aria-hidden="true">+</span>
                  </summary>
                  <p className="px-4 pb-4 text-slate-700">{t(`landing.${q}_a`, { price })}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        {/* Final call to action */}
        <section className="mx-auto w-full max-w-5xl px-4 py-12">
          <div className="flex flex-col items-start gap-5 rounded-2xl bg-emerald-800 p-6 text-white sm:flex-row sm:items-center sm:justify-between sm:p-8">
            <div>
              <h2 className="text-2xl font-bold">{t('landing.final_title')}</h2>
              <p className="mt-1 text-emerald-50">{t('landing.final_text')}</p>
            </div>
            <Link to="/login"
                  className="inline-flex min-h-12 shrink-0 items-center justify-center rounded-xl bg-white px-6 text-lg font-semibold text-emerald-800 hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-emerald-800">
              {t('landing.cta_start')}
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex w-full max-w-5xl flex-col items-center gap-2 px-4 py-6 text-center text-sm text-slate-600 sm:flex-row sm:justify-between sm:text-left">
          <div className="flex items-center gap-2">
            <Logo className="h-6 w-6" />
            <span><span className="font-bold text-emerald-700">{t('app.name')}</span> · {t('app.tagline')}</span>
          </div>
          <p>{t('landing.copyright', { year: digits(String(new Date().getFullYear()), lang) })}</p>
        </div>
      </footer>
    </div>
  )
}

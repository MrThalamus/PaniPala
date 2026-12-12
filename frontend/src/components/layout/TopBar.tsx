import { useTranslation } from 'react-i18next'
import LanguageToggle from '../LanguageToggle.tsx'

export default function TopBar() {
  const { t } = useTranslation()
  return (
    <header className="sticky top-0 z-10 flex h-14 items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
      <p className="truncate text-lg font-bold text-emerald-700 md:invisible">{t('app.name')}</p>
      <LanguageToggle />
    </header>
  )
}

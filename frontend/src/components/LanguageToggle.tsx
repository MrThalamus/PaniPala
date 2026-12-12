import { useTranslation } from 'react-i18next'

export default function LanguageToggle() {
  const { i18n, t } = useTranslation()
  const isBn = i18n.language === 'bn'
  return (
    <button
      type="button"
      onClick={() => i18n.changeLanguage(isBn ? 'en' : 'bn')}
      aria-label={t('common.switch_language')}
      title={t('common.switch_language')}
      className="min-h-11 min-w-11 rounded-lg border border-emerald-200 bg-white px-3 text-sm font-semibold text-emerald-800 hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
    >
      {/* Language names are shown in their own script on purpose. */}
      {isBn ? 'English' : 'বাংলা'}
    </button>
  )
}

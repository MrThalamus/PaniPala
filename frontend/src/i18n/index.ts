import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import bn from './bn.json'
import en from './en.json'

export type Lang = 'bn' | 'en'
export const LANG_STORAGE_KEY = 'panipala.lang'

function initialLang(): Lang {
  // Phase 3 adds user.language (from /me) ahead of localStorage.
  const stored = typeof localStorage !== 'undefined' ? localStorage.getItem(LANG_STORAGE_KEY) : null
  return stored === 'en' ? 'en' : 'bn'
}

function applyHtmlLang(lang: string) {
  if (typeof document !== 'undefined') document.documentElement.lang = lang
}

i18n.use(initReactI18next).init({
  resources: { bn: { translation: bn }, en: { translation: en } },
  lng: initialLang(),
  fallbackLng: 'bn',
  interpolation: { escapeValue: false },
})

applyHtmlLang(i18n.language)
i18n.on('languageChanged', (lng) => {
  applyHtmlLang(lng)
  localStorage.setItem(LANG_STORAGE_KEY, lng)
})

export default i18n

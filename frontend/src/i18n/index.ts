import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import en from '@/locales/en.json'
import kn from '@/locales/kn.json'
import hi from '@/locales/hi.json'
import mr from '@/locales/mr.json'
import te from '@/locales/te.json'
import ta from '@/locales/ta.json'
import ml from '@/locales/ml.json'

/**
 * Central i18n setup. All UI text lives in src/locales/{en,kn,hi,mr,te,ta,ml}.json — components
 * call `t('some.key')` and never hard-code strings. Switching language re-renders
 * every component using `useTranslation()` instantly, without a page reload.
 */
export const SUPPORTED_LANGUAGES = ['en', 'kn', 'hi', 'mr', 'te', 'ta', 'ml'] as const
export type Language = (typeof SUPPORTED_LANGUAGES)[number]
export const LANGUAGE_STORAGE_KEY = 'agri-intelligence.language'

export const resources = {
  en: { translation: en },
  kn: { translation: kn },
  hi: { translation: hi },
  mr: { translation: mr },
  te: { translation: te },
  ta: { translation: ta },
  ml: { translation: ml },
} as const

export function isLanguage(value: unknown): value is Language {
  return typeof value === 'string' && (SUPPORTED_LANGUAGES as readonly string[]).includes(value)
}

/** Saved choice → otherwise English. (Read on every app start = persistence after refresh.) */
export function detectInitialLanguage(): Language {
  try {
    const saved = window.localStorage.getItem(LANGUAGE_STORAGE_KEY)
    if (isLanguage(saved)) return saved
  } catch {
    // localStorage unavailable (private mode) — fall through to default.
  }
  return 'en'
}

/** Each language's own name, written in its own script (used by the language menu). */
export const LANGUAGE_NATIVE_NAMES: Record<Language, string> = {
  en: 'English',
  kn: 'ಕನ್ನಡ',
  hi: 'हिन्दी',
  mr: 'मराठी',
  te: 'తెలుగు',
  ta: 'தமிழ்',
  ml: 'മലയാളം',
}

function applyDocumentLanguage(lng: string) {
  if (typeof document !== 'undefined') document.documentElement.lang = lng
}

export async function setLanguage(lng: Language) {
  try {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, lng)
  } catch {
    // ignore storage failures; the switch still works for this session
  }
  await i18n.changeLanguage(lng)
}

i18n.on('languageChanged', applyDocumentLanguage)

void i18n.use(initReactI18next).init({
  resources,
  lng: detectInitialLanguage(),
  fallbackLng: 'en',
  supportedLngs: SUPPORTED_LANGUAGES,
  interpolation: { escapeValue: false }, // React already escapes output
  returnNull: false,
  initAsync: false, // resources are bundled, so initialise synchronously
})
applyDocumentLanguage(i18n.language)

export default i18n

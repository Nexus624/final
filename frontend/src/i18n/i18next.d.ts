import 'i18next'
import type en from '@/locales/en.json'

// Type-safe keys: a typo in t('...') becomes a TypeScript error.
declare module 'i18next' {
  interface CustomTypeOptions {
    defaultNS: 'translation'
    resources: { translation: typeof en }
  }
}

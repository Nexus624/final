import type { Language } from '@/i18n'

/**
 * Numbers always use Indian digit grouping (₹2,45,000) and Latin digits in ALL
 * languages, so figures read identically whichever language is selected.
 * Only words and dates are localised.
 */
const NUMBER_LOCALE = 'en-IN'
const DATE_LOCALE: Record<Language, string> = {
  en: 'en-IN',
  kn: 'kn-IN',
  hi: 'hi-IN',
  mr: 'mr-IN',
  te: 'te-IN',
  ta: 'ta-IN',
  ml: 'ml-IN',
}

export const dateLocale = (lang: string) => DATE_LOCALE[lang as Language] ?? 'en-IN'

export function formatCurrency(value: number): string {
  return new Intl.NumberFormat(NUMBER_LOCALE, { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(value)
}

export function formatNumber(value: number, maximumFractionDigits = 2): string {
  return new Intl.NumberFormat(NUMBER_LOCALE, { maximumFractionDigits }).format(value)
}

export function formatPercent(fraction: number): string {
  const sign = fraction > 0 ? '+' : ''
  return sign + new Intl.NumberFormat(NUMBER_LOCALE, { style: 'percent', maximumFractionDigits: 1 }).format(fraction)
}

export function formatDate(value: string | Date, lang: Language): string {
  const d = typeof value === 'string' ? new Date(value) : value
  return new Intl.DateTimeFormat(DATE_LOCALE[lang], { day: 'numeric', month: 'short', year: 'numeric' }).format(d)
}

export function formatDateTime(value: string | Date, lang: Language): string {
  const d = typeof value === 'string' ? new Date(value) : value
  return new Intl.DateTimeFormat(DATE_LOCALE[lang], { dateStyle: 'medium', timeStyle: 'short' }).format(d)
}

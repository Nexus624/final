import en from '@/locales/en.json'
import kn from '@/locales/kn.json'
import hi from '@/locales/hi.json'
import mr from '@/locales/mr.json'
import te from '@/locales/te.json'
import ta from '@/locales/ta.json'
import ml from '@/locales/ml.json'
import { NAV_ITEMS } from '@/config/navigation'
import i18n, { LANGUAGE_STORAGE_KEY, SUPPORTED_LANGUAGES, detectInitialLanguage, setLanguage } from '@/i18n'

type Json = string | Json[] | { [k: string]: Json }

/** Flatten to "a.b.c" → value, keeping arrays as a single leaf with their length. */
function flatten(obj: Json, prefix = ''): Record<string, string> {
  if (typeof obj === 'string') return { [prefix]: obj }
  if (Array.isArray(obj)) return { [prefix]: `array:${obj.length}`, ...Object.assign({}, ...obj.map((v, i) => flatten(v, `${prefix}[${i}]`))) }
  return Object.assign({}, ...Object.entries(obj).map(([k, v]) => flatten(v, prefix ? `${prefix}.${k}` : k)))
}

/** Each translation must be written in its own script (Hindi and Marathi share Devanagari). */
const LOCALES = {
  kn: { data: kn, script: /[\u0C80-\u0CFF]/ },
  hi: { data: hi, script: /[\u0900-\u097F]/ },
  mr: { data: mr, script: /[\u0900-\u097F]/ },
  te: { data: te, script: /[\u0C00-\u0C7F]/ },
  ta: { data: ta, script: /[\u0B80-\u0BFF]/ },
  ml: { data: ml, script: /[\u0D00-\u0D7F]/ },
} as const
/** Values that are the same in every language: brand, language names, a dash, a bare percentage. */
const SCRIPT_EXEMPT = new Set(['app.name', 'language.en', 'language.kn', 'common.notAvailable', 'assistant.answers.excess.value'])

describe('translation files', () => {
  const fen = flatten(en as Json)
  const vars = (s: string) => (s.match(/{{\s*\w+\s*}}/g) ?? []).sort()

  it('covers every supported language', () => {
    expect(['en', ...Object.keys(LOCALES)].sort()).toEqual([...SUPPORTED_LANGUAGES].sort())
  })

  describe.each(Object.entries(LOCALES))('%s', (lang, { data, script }) => {
    const f = flatten(data as Json)

    it('has exactly the same keys and array lengths as English', () => {
      expect(Object.keys(f).sort()).toEqual(Object.keys(fen).sort())
      for (const [k, v] of Object.entries(fen)) if (v.startsWith('array:')) expect(f[k], k).toBe(v)
    })

    it('has no empty strings', () => {
      for (const [k, v] of Object.entries(f)) expect(v.trim(), `${lang}.${k}`).not.toBe('')
    })

    it('keeps the same {{placeholders}} as English', () => {
      for (const k of Object.keys(fen)) expect(vars(f[k] ?? ''), `${lang}.${k}`).toEqual(vars(fen[k]))
    })

    it('is written in its own script, not left in English', () => {
      for (const [k, v] of Object.entries(f)) {
        if (SCRIPT_EXEMPT.has(k) || v.startsWith('array:')) continue
        expect(script.test(v), `${lang}.${k} = ${v}`).toBe(true)
      }
    })
  })

  it('English has no empty strings', () => {
    for (const [k, v] of Object.entries(fen)) expect(v.trim(), k).not.toBe('')
  })

  it('every navigation item has a distinct label in every language', () => {
    for (const [lang, { data }] of Object.entries(LOCALES)) {
      const labels = NAV_ITEMS.map((item) => data.nav.items[item.key as keyof typeof data.nav.items].label)
      expect(new Set(labels).size, lang).toBe(NAV_ITEMS.length)
    }
    expect(kn.units.quintal).toBe('ಕ್ವಿಂಟಾಲ್')
  })
})

describe('language persistence', () => {
  it('defaults to English, then remembers the saved choice', async () => {
    expect(detectInitialLanguage()).toBe('en')
    await setLanguage('kn')
    expect(window.localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe('kn')
    expect(detectInitialLanguage()).toBe('kn') // what the app reads after a refresh
    expect(i18n.language).toBe('kn')
    expect(document.documentElement.lang).toBe('kn')
  })

  it('ignores a corrupted stored value', () => {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, 'xx')
    expect(detectInitialLanguage()).toBe('en')
  })
})

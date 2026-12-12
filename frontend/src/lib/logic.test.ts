import { formatCurrency, formatDate, formatPercent } from './format'
import { loadPreferences, savePreferences } from './preferences'

describe('formatting', () => {
  it('uses Indian digit grouping and rupee sign', () => {
    expect(formatCurrency(245000)).toBe('₹2,45,000')
    expect(formatPercent(0.05)).toBe('+5%')
  })
  it('localises dates per language', () => {
    expect(formatDate('2026-12-12', 'en')).toMatch(/12 Dec 2026/)
    expect(formatDate('2026-12-12', 'kn')).toMatch(/ಡಿಸೆಂ/)
  })
})

describe('preferences (device storage)', () => {
  it('saves and loads any crop id, ignoring corrupted values', () => {
    expect(loadPreferences()).toEqual({ crops: [], usualQuantity: undefined })
    savePreferences({ crops: ['tomato', 'coriander_leaves'], usualQuantity: 20 })
    expect(loadPreferences()).toEqual({ crops: ['tomato', 'coriander_leaves'], usualQuantity: 20 })
    window.localStorage.setItem('agri-intelligence.farmer-preferences', '{"crops":["mango","<script>",7],"usualQuantity":-3}')
    expect(loadPreferences()).toEqual({ crops: ['mango'], usualQuantity: undefined })
    window.localStorage.setItem('agri-intelligence.farmer-preferences', 'not json')
    expect(loadPreferences().crops).toEqual([])
  })
})

/**
 * Stable identifiers shared with the backend (app/core/catalog.py). Never translated;
 * display names come from the locale files (`crops.<id>`, `markets.<id>`, `locations.<id>`).
 */
export const CROP_IDS = ['tomato', 'onion'] as const
export const MARKET_IDS = ['hubballi', 'bengaluru', 'belagavi'] as const
/** Where a farmer can start from: the three markets plus nearby towns. */
export const LOCATION_IDS = [
  'hubballi',
  'bengaluru',
  'belagavi',
  'dharwad',
  'haveri',
  'gadag',
  'davanagere',
  'tumakuru',
  'kolar',
  'chikkaballapur',
] as const

export type CropId = (typeof CROP_IDS)[number]
export type MarketId = (typeof MARKET_IDS)[number]
export type LocationId = (typeof LOCATION_IDS)[number]

export const isCropId = (v: unknown): v is CropId => typeof v === 'string' && (CROP_IDS as readonly string[]).includes(v)
export const isMarketId = (v: unknown): v is MarketId =>
  typeof v === 'string' && (MARKET_IDS as readonly string[]).includes(v)
export const isLocationId = (v: unknown): v is LocationId =>
  typeof v === 'string' && (LOCATION_IDS as readonly string[]).includes(v)

/** Upper bound for a single farmer's selling quantity, to catch typos (e.g. 20000 instead of 20). */
export const MAX_SELL_QUANTITY_QTL = 10_000
/** Selling day offsets offered in the forms: 0 = today (observed price), 1..7 = predicted price. */
export const SELL_DAY_OPTIONS = [0, 1, 2, 3, 5, 7] as const

/** Fixed colour per market, used in every chart so a market keeps one colour everywhere. */
export const MARKET_COLORS: Record<MarketId, string> = {
  hubballi: '#0f9d6b',
  bengaluru: '#2563eb',
  belagavi: '#d97706',
}

/** Status colours for map marks (always shown with a text label too). */
export const STATUS_COLORS = {
  surplus: '#dc2626',
  shortage: '#d97706',
  balanced: '#059669',
  unknown: '#64748b',
} as const

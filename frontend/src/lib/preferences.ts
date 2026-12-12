/** Farmer preferences are stored only on this device (localStorage). */
const PREFS_KEY = 'agri-intelligence.farmer-preferences'
const CROP_ID = /^[a-z0-9_]{2,60}$/
const MAX_CROPS = 12

export interface FarmerPreferences {
  /** Crop-master ids (any of the crops the backend knows), most important first. */
  crops: string[]
  usualQuantity?: number
}

function read(key: string): unknown {
  try {
    const raw = window.localStorage.getItem(key)
    return raw ? JSON.parse(raw) : undefined
  } catch {
    return undefined
  }
}

/** Validates stored data so a corrupted or old value can never crash the UI. */
export function loadPreferences(): FarmerPreferences {
  const raw = read(PREFS_KEY) as Partial<FarmerPreferences> | undefined
  const crops = Array.isArray(raw?.crops)
    ? [...new Set(raw.crops.filter((c): c is string => typeof c === 'string' && CROP_ID.test(c)))].slice(0, MAX_CROPS)
    : []
  return {
    crops,
    usualQuantity:
      typeof raw?.usualQuantity === 'number' && raw.usualQuantity > 0 && raw.usualQuantity <= 100_000 ? raw.usualQuantity : undefined,
  }
}

export function savePreferences(prefs: FarmerPreferences) {
  try {
    window.localStorage.setItem(PREFS_KEY, JSON.stringify({ crops: prefs.crops.slice(0, MAX_CROPS), usualQuantity: prefs.usualQuantity }))
  } catch {
    // storage full/disabled: preferences simply aren't remembered
  }
}

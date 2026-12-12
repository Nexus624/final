import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useHealthContext } from '@/components/layout/HealthContext'
import { api } from '@/lib/api'
import type { CropInfo, Region } from '@/types/market'

export interface UserLocation {
  state_code: string | null
  district: string | null
  market_key: string | null
  market_name: string | null
}

const EMPTY_LOCATION: UserLocation = { state_code: null, district: null, market_key: null, market_name: null }
export const LOCATION_STORAGE_KEY = 'agri-intelligence.location'

function readLocation(): UserLocation {
  try {
    const raw = window.localStorage.getItem(LOCATION_STORAGE_KEY)
    if (!raw) return EMPTY_LOCATION
    const v = JSON.parse(raw) as Partial<UserLocation>
    return { ...EMPTY_LOCATION, ...v }
  } catch {
    return EMPTY_LOCATION
  }
}

interface MarketState {
  crops: CropInfo[]
  categories: string[]
  regions: Region[]
  catalogLoaded: boolean
  /** Crop name in the current language (falls back to English, then the id). */
  cropName: (id: string | null | undefined) => string
  regionName: (code: string | null | undefined) => string
  location: UserLocation
  setLocation: (loc: Partial<UserLocation>) => void
  clearLocation: () => void
  /** Bumps after a sync or import so pages refetch market data. */
  dataVersion: number
  bumpData: () => void
}

const MarketContext = createContext<MarketState | null>(null)

/** Crop master, states/UTs and the farmer's chosen location, shared by the header and every market page. */
export function MarketProvider({ children }: { children: ReactNode }) {
  const { i18n } = useTranslation()
  const { error: healthError } = useHealthContext()
  const [crops, setCrops] = useState<CropInfo[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [regions, setRegions] = useState<Region[]>([])
  const [catalogLoaded, setCatalogLoaded] = useState(false)
  const [location, setLocationState] = useState<UserLocation>(readLocation)
  const [dataVersion, setDataVersion] = useState(0)
  const wasOffline = useRef(false)

  const loadCatalog = useCallback(() => {
    Promise.all([api.crops(), api.regions()])
      .then(([c, r]) => {
        setCrops(c.crops)
        setCategories(c.categories)
        setRegions(r.regions)
        setCatalogLoaded(true)
      })
      .catch(() => setCatalogLoaded(false))
  }, [])

  useEffect(() => {
    loadCatalog()
  }, [loadCatalog, dataVersion])

  // Reload once the server comes back after being offline.
  useEffect(() => {
    if (healthError) wasOffline.current = true
    else if (wasOffline.current) {
      wasOffline.current = false
      loadCatalog()
    }
  }, [healthError, loadCatalog])

  const setLocation = useCallback((loc: Partial<UserLocation>) => {
    setLocationState((prev) => {
      const next = { ...prev, ...loc }
      try {
        window.localStorage.setItem(LOCATION_STORAGE_KEY, JSON.stringify(next))
      } catch {
        // not remembered if storage is unavailable
      }
      return next
    })
  }, [])
  const clearLocation = useCallback(() => setLocation(EMPTY_LOCATION), [setLocation])
  const bumpData = useCallback(() => setDataVersion((v) => v + 1), [])

  const lang = i18n.language
  const value = useMemo<MarketState>(() => {
    const byId = new Map(crops.map((c) => [c.id, c]))
    const byCode = new Map(regions.map((r) => [r.code, r]))
    return {
      crops,
      categories,
      regions,
      catalogLoaded,
      cropName: (id) => {
        if (!id) return ''
        const c = byId.get(id)
        return c?.names[lang as keyof CropInfo['names']] || c?.names.en || id
      },
      regionName: (code) => (code ? byCode.get(code)?.name ?? code : ''),
      location,
      setLocation,
      clearLocation,
      dataVersion,
      bumpData,
    }
  }, [crops, categories, regions, catalogLoaded, lang, location, setLocation, clearLocation, dataVersion, bumpData])

  return <MarketContext.Provider value={value}>{children}</MarketContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useMarket(): MarketState {
  const ctx = useContext(MarketContext)
  if (!ctx) throw new Error('useMarket must be used inside MarketProvider')
  return ctx
}

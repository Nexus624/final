import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'

export const DETAILS_STORAGE_KEY = 'agri-intelligence.show-details'

function readDetails(): boolean {
  try {
    return window.localStorage.getItem(DETAILS_STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

interface DetailsState {
  /** Extra technical columns and charts (model accuracy, rule text, ranges). Off by default. */
  showDetails: boolean
  setShowDetails: (v: boolean) => void
}

const DetailsContext = createContext<DetailsState | null>(null)

/** One interface for everyone; pages offer a "Show details" expander that is remembered on this device. */
export function DetailsProvider({ children }: { children: ReactNode }) {
  const [showDetails, setState] = useState(readDetails)
  const setShowDetails = useCallback((v: boolean) => {
    setState(v)
    try {
      window.localStorage.setItem(DETAILS_STORAGE_KEY, v ? '1' : '0')
    } catch {
      // not remembered if storage is unavailable
    }
  }, [])
  const value = useMemo(() => ({ showDetails, setShowDetails }), [showDetails, setShowDetails])
  return <DetailsContext.Provider value={value}>{children}</DetailsContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useDetails(): DetailsState {
  const ctx = useContext(DetailsContext)
  if (!ctx) throw new Error('useDetails must be used inside DetailsProvider')
  return ctx
}

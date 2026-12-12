import { FileText, FlaskConical, Home, IndianRupee, LineChart, Map as MapIcon, RadioTower, Settings, Siren, Sprout, Store, type LucideIcon } from 'lucide-react'

/**
 * Single source of truth for the app's pages: drives the sidebar, mobile nav,
 * router and page headers. Text comes from `nav.items.<key>` in the locale files.
 */
export type NavKey =
  | 'home'
  | 'mandiPrices'
  | 'bestMarket'
  | 'pricePrediction'
  | 'marketSignals'
  | 'marketMap'
  | 'myCrops'
  | 'simulation'
  | 'reports'
  | 'dataSources'
  | 'settings'

export interface NavItem {
  key: NavKey
  path: string
  icon: LucideIcon
  group: 'main' | 'workspace' | 'tools'
  /** Shown in the phone's bottom bar (keep to 4). */
  mobilePrimary?: boolean
}

export const NAV_ITEMS: NavItem[] = [
  // Every page works on the same pan-India mandi records (official data.gov.in / Agmarknet, or imported CSV).
  { key: 'home', path: '/', icon: Home, group: 'main', mobilePrimary: true },
  { key: 'mandiPrices', path: '/mandi-prices', icon: IndianRupee, group: 'main', mobilePrimary: true },
  { key: 'bestMarket', path: '/best-market', icon: Store, group: 'main', mobilePrimary: true },
  { key: 'pricePrediction', path: '/price-prediction', icon: LineChart, group: 'main' },
  { key: 'marketSignals', path: '/market-signals', icon: Siren, group: 'main', mobilePrimary: true },
  { key: 'marketMap', path: '/market-map', icon: MapIcon, group: 'main' },
  { key: 'myCrops', path: '/my-crops', icon: Sprout, group: 'workspace' },
  { key: 'simulation', path: '/what-if', icon: FlaskConical, group: 'workspace' },
  { key: 'reports', path: '/reports', icon: FileText, group: 'workspace' },
  { key: 'dataSources', path: '/data-sources', icon: RadioTower, group: 'tools' },
  { key: 'settings', path: '/settings', icon: Settings, group: 'tools' },
]

/** Older URLs keep working: pages that were merged into the pan-India pages redirect there. */
export const LEGACY_REDIRECTS: Record<string, string> = {
  '/market-prices': '/mandi-prices',
  '/market-intelligence': '/mandi-prices',
  '/supply-demand': '/market-signals',
  '/alerts': '/market-signals',
  '/advanced': '/price-prediction',
  '/forecasting': '/price-prediction',
  '/recommendations': '/best-market',
  '/simulator': '/what-if',
  '/data': '/data-sources',
  '/data-management': '/data-sources',
}

export const NAV_GROUPS: NavItem['group'][] = ['main', 'workspace', 'tools']

export function findNavItem(key: NavKey): NavItem {
  const item = NAV_ITEMS.find((n) => n.key === key)
  if (!item) throw new Error(`Unknown nav item: ${key}`)
  return item
}

export function matchNavItem(pathname: string): NavItem | undefined {
  return NAV_ITEMS.find((i) => (i.path === '/' ? pathname === '/' : pathname.startsWith(i.path)))
}

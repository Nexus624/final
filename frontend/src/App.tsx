import { lazy, Suspense, type ComponentType, type JSX, type LazyExoticComponent } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { LoadingState } from '@/components/common/StateViews'
import { AppShell } from '@/components/layout/AppShell'
import { HealthProvider } from '@/components/layout/HealthContext'
import { TooltipProvider } from '@/components/ui/tooltip'
import { LEGACY_REDIRECTS, NAV_ITEMS, type NavKey } from '@/config/navigation'
import { DetailsProvider } from '@/context/DetailsContext'
import { MarketProvider } from '@/context/MarketContext'
import { HomePage } from '@/pages/HomePage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import '@/i18n'

/** Pages other than the dashboard load on demand, keeping the first download small. */
const page = <K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K): LazyExoticComponent<ComponentType> =>
  lazy(() => load().then((m) => ({ default: m[name] })))

/** One working page per navigation entry. */
const PAGES: Record<NavKey, ComponentType> = {
  home: HomePage,
  mandiPrices: page(() => import('@/pages/MandiPricesPage'), 'MandiPricesPage'),
  marketSignals: page(() => import('@/pages/MarketSignalsPage'), 'MarketSignalsPage'),
  marketMap: page(() => import('@/pages/MarketMapPage'), 'MarketMapPage'),
  dataSources: page(() => import('@/pages/DataSourcesPage'), 'DataSourcesPage'),
  myCrops: page(() => import('@/pages/MyCropsPage'), 'MyCropsPage'),
  pricePrediction: page(() => import('@/pages/PricePredictionPage'), 'PricePredictionPage'),
  bestMarket: page(() => import('@/pages/BestMarketPage'), 'BestMarketPage'),
  simulation: page(() => import('@/pages/SimulationPage'), 'SimulationPage'),
  reports: page(() => import('@/pages/ReportsPage'), 'ReportsPage'),
  settings: page(() => import('@/pages/SettingsPage'), 'SettingsPage'),
}

export function AppRoutes() {
  return (
    <Suspense fallback={<LoadingState />}>
      <Routes>
        <Route element={<AppShell />}>
          {NAV_ITEMS.map((item) => {
            const Page = PAGES[item.key]
            return item.path === '/' ? (
              <Route key={item.key} index element={<Page />} />
            ) : (
              <Route key={item.key} path={item.path} element={<Page />} />
            )
          })}
          {Object.entries(LEGACY_REDIRECTS).map(([from, to]) => (
            <Route key={from} path={from} element={<Navigate to={to} replace />} />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  )
}

export function Providers({ children }: { children: JSX.Element }) {
  return (
    <TooltipProvider>
      <DetailsProvider>
        <HealthProvider>
          <MarketProvider>{children}</MarketProvider>
        </HealthProvider>
      </DetailsProvider>
    </TooltipProvider>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Providers>
        <AppRoutes />
      </Providers>
    </BrowserRouter>
  )
}

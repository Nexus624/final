import { Suspense } from 'react'
import { Outlet } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { LoadingState } from '@/components/common/StateViews'
import { AgriVoiceWidget } from './AgriVoiceWidget'
import { MobileBottomNav } from './MobileBottomNav'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

/**
 * Application frame: a maize-field photo fixed behind everything; the frosted white glass
 * panels sit on top of it.
 */
export function AppShell() {
  const { t } = useTranslation()
  return (
    <div className="relative min-h-svh">
      <div aria-hidden className="fixed inset-0 -z-10 overflow-hidden bg-white print:hidden">
        <div className="absolute inset-0 bg-cover bg-center" style={{ backgroundImage: "url('/backgrounds/maize-field.jpg')" }} />
      </div>
      <a
        href="#main"
        className="focus:bg-sun focus:text-sun-foreground sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:px-4 focus:py-2"
      >
        {t('app.skipToContent')}
      </a>
      <Sidebar />
      <div className="lg:pl-68 print:pl-0">
        <Topbar />
        <main id="main" className="mx-auto w-full max-w-7xl px-4 pt-6 pb-28 sm:px-6 lg:py-8">
          <Suspense fallback={<LoadingState />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
      <MobileBottomNav />
      <AgriVoiceWidget />
    </div>
  )
}

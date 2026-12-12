import { Settings } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ApiStatusIndicator } from '@/components/common/ApiStatusIndicator'
import { LanguageSwitcher } from '@/components/common/LanguageSwitcher'
import { GlobalSearch } from '@/components/header/GlobalSearch'
import { LocationSelector } from '@/components/header/LocationSelector'
import { NotificationBell } from '@/components/header/NotificationBell'
import { BrandMark } from './BrandMark'

/** Logo (small screens), search, location, language, notifications, settings. One interface for everyone. */
export function Topbar() {
  const { t } = useTranslation()
  return (
    <header className="glass-dark sticky top-0 z-20 border-b print:hidden">
      <div className="flex h-14 items-center gap-1.5 px-3 sm:gap-2 sm:px-5 lg:h-16">
        <div className="shrink-0 lg:hidden">
          <BrandMark compact />
        </div>
        <GlobalSearch className="hidden max-w-md flex-1 md:block" />
        <div className="flex-1 md:hidden" />
        <LocationSelector />
        <LanguageSwitcher className="hidden sm:inline-flex" />
        <NotificationBell />
        <Link
          to="/settings"
          aria-label={t('nav.items.settings.label')}
          className="flex min-h-10 items-center rounded-xl px-2.5 text-slate-700 outline-none hover:bg-emerald-600/10 focus-visible:ring-[3px] focus-visible:ring-sidebar-primary/50"
        >
          <Settings className="size-5" aria-hidden />
        </Link>
        <ApiStatusIndicator compact className="hidden sm:inline-flex" />
      </div>
      <div className="flex items-center gap-2 px-3 pb-2 md:hidden">
        <GlobalSearch className="flex-1" />
        <LanguageSwitcher className="sm:hidden" />
      </div>
    </header>
  )
}

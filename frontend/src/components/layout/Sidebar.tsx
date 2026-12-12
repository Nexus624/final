import { BrandMark } from './BrandMark'
import { SidebarNav } from './SidebarNav'
import { ApiStatusIndicator } from '@/components/common/ApiStatusIndicator'
import { APP_VERSION } from '@/config/version'

/** Fixed desktop sidebar in dark glass (below lg the bottom bar + drawer take over). */
export function Sidebar() {
  return (
    <aside className="glass-dark fixed inset-y-0 left-0 z-30 hidden w-68 flex-col border-r lg:flex print:hidden">
      <div className="flex h-20 items-center px-5">
        <BrandMark />
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-2">
        <SidebarNav />
      </div>
      <div className="border-sidebar-border border-t px-5 py-4">
        <ApiStatusIndicator />
        <p className="text-sidebar-foreground/50 mt-2 text-xs" data-testid="app-version">v{APP_VERSION}</p>
      </div>
    </aside>
  )
}

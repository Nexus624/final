import { NavLink } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { NAV_GROUPS, NAV_ITEMS } from '@/config/navigation'
import { cn } from '@/lib/utils'

/** Farmer menu first; technical modules in a separate, quieter "Advanced tools" group. */
export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation()
  return (
    <nav aria-label={t('nav.groups.main')} className="flex flex-col gap-6">
      {NAV_GROUPS.map((group) => (
        <div key={group}>
          <div className="text-sidebar-muted mb-2 px-3 text-xs font-semibold tracking-wider uppercase">{t(`nav.groups.${group}`)}</div>
          <ul className="flex flex-col gap-1">
            {NAV_ITEMS.filter((i) => i.group === group).map((item) => (
              <li key={item.key}>
                <NavLink
                  to={item.path}
                  end={item.path === '/'}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      'flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-sidebar-primary/50',
                      group === 'main' ? 'text-[15px]' : 'text-sm',
                      isActive
                        ? 'bg-sidebar-primary text-sidebar-primary-foreground font-semibold shadow-md'
                        : 'text-sidebar-foreground/85 hover:bg-sidebar-accent hover:text-emerald-900',
                    )
                  }
                >
                  <item.icon className="size-5 shrink-0" aria-hidden />
                  {t(`nav.items.${item.key}.label`)}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  )
}

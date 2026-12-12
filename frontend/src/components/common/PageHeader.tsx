import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { findNavItem, type NavKey } from '@/config/navigation'

interface PageHeaderProps {
  navKey: NavKey
  /** Right-aligned slot for real, working actions only. */
  actions?: ReactNode
}

/** Page title on the dark landscape layer (white text). */
export function PageHeader({ navKey, actions }: PageHeaderProps) {
  const { t } = useTranslation()
  const item = findNavItem(navKey)
  const Icon = item.icon
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div className="flex items-start gap-4">
        <div className="glass-dark text-sidebar-primary flex size-12 shrink-0 items-center justify-center rounded-2xl border">
          <Icon className="size-6" aria-hidden />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">{t(`nav.items.${navKey}.label`)}</h1>
          <p className="mt-1 max-w-2xl text-base text-slate-600">{t(`nav.items.${navKey}.description`)}</p>
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}

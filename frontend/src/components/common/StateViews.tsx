import type { ReactNode } from 'react'
import { AlertTriangle, Inbox, RotateCw } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { BrandLogoMark, FarmerAvatar } from './Illustrations'

/** Shown while data is being fetched: the logo leaf gently pulses. */
export function LoadingState({ title, className }: { title?: string; className?: string }) {
  const { t } = useTranslation()
  return (
    <div role="status" className={cn('text-muted-foreground flex flex-col items-center justify-center gap-3 py-10 text-base', className)}>
      <BrandLogoMark className="size-10 animate-pulse" />
      {title ?? t('common.loading')}
    </div>
  )
}

interface EmptyStateProps {
  title: string
  description?: ReactNode
  className?: string
  icon?: ReactNode
  /** Show the farmer character instead of an icon (friendly, farmer-facing pages). */
  farmer?: boolean
  children?: ReactNode
}

/** Shown when a request succeeded but there is nothing to display. */
export function EmptyState({ title, description, className, icon, farmer, children }: EmptyStateProps) {
  return (
    <div className={cn('flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/85 px-6 py-10 text-center text-slate-900', className)}>
      {farmer ? (
        <FarmerAvatar decorative className="mb-3 size-24" />
      ) : (
        <div className="bg-muted text-muted-foreground mb-3 flex size-12 items-center justify-center rounded-full">
          {icon ?? <Inbox className="size-6" aria-hidden />}
        </div>
      )}
      <h3 className="text-lg font-semibold">{title}</h3>
      {description && <div className="mt-1 max-w-md text-base text-slate-600">{description}</div>}
      {children && <div className="mt-5">{children}</div>}
    </div>
  )
}

/** Shown when a request failed. `onRetry` re-runs the real request. */
export function ErrorState({
  title,
  description,
  className,
  onRetry,
}: {
  title: string
  description?: ReactNode
  className?: string
  onRetry?: () => void
}) {
  const { t } = useTranslation()
  return (
    <div role="alert" className={cn('border-destructive/30 bg-destructive/5 flex flex-col items-center rounded-xl border px-6 py-8 text-center', className)}>
      <AlertTriangle className="text-destructive mb-2 size-7" aria-hidden />
      <h3 className="text-lg font-semibold">{title}</h3>
      {description && <p className="mt-1 max-w-md text-base text-slate-600">{description}</p>}
      {onRetry && (
        <Button variant="outline" size="lg" className="mt-4" onClick={onRetry}>
          <RotateCw /> {t('common.retry')}
        </Button>
      )}
    </div>
  )
}

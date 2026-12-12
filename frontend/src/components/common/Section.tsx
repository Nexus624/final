import type { ReactNode } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'

/** Glass card with an optional icon, title, subtitle and right-hand actions. */
export function Section({
  title,
  subtitle,
  icon,
  actions,
  children,
  className,
  contentClassName,
}: {
  title: ReactNode
  subtitle?: ReactNode
  icon?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  contentClassName?: string
}) {
  return (
    <Card className={className}>
      <CardHeader className="flex flex-row flex-wrap items-start gap-3">
        {icon && <span className="bg-secondary text-primary flex size-10 shrink-0 items-center justify-center rounded-xl">{icon}</span>}
        <div className="min-w-0 flex-[1_1_12rem]">
          <CardTitle className="text-lg">{title}</CardTitle>
          {subtitle && <CardDescription className="mt-1 text-sm">{subtitle}</CardDescription>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </CardHeader>
      <CardContent className={cn('flex flex-1 flex-col', contentClassName)}>{children}</CardContent>
    </Card>
  )
}

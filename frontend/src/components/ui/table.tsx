import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

/** Scrollable on small screens; numbers right-aligned via the `num` class. */
export function Table({ className, ...props }: ComponentProps<'table'>) {
  return (
    <div className="-mx-1 overflow-x-auto px-1">
      <table className={cn('w-full border-collapse text-sm sm:text-base', className)} {...props} />
    </div>
  )
}
export const Th = ({ className, ...p }: ComponentProps<'th'>) => (
  <th scope="col" className={cn('text-muted-foreground border-b px-3 py-2 text-left text-xs font-semibold tracking-wide whitespace-nowrap uppercase', className)} {...p} />
)
export const Td = ({ className, ...p }: ComponentProps<'td'>) => <td className={cn('border-b border-border/60 px-3 py-2.5 align-top', className)} {...p} />
export const num = 'text-right tabular-nums whitespace-nowrap'

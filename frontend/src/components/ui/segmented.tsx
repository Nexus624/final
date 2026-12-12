import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface SegmentOption<T extends string | number> {
  value: T
  label: ReactNode
}

/** Large, touch-friendly single-choice control (radio group semantics). */
export function Segmented<T extends string | number>({
  label,
  value,
  options,
  onChange,
  className,
  size = 'md',
}: {
  label: string
  value: T
  options: SegmentOption<T>[]
  onChange: (v: T) => void
  className?: string
  size?: 'sm' | 'md'
}) {
  return (
    <div role="radiogroup" aria-label={label} className={cn('inline-flex flex-wrap gap-1 rounded-2xl bg-black/5 p-1', className)}>
      {options.map((o) => {
        const active = o.value === value
        return (
          <button
            key={String(o.value)}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={cn(
              'focus-visible:ring-ring/50 inline-flex items-center gap-2 rounded-xl font-semibold transition-colors outline-none focus-visible:ring-[3px]',
              size === 'sm' ? 'min-h-9 px-3 text-sm' : 'min-h-11 px-4 text-base',
              active ? 'bg-primary text-primary-foreground shadow' : 'text-card-foreground/80 hover:bg-white/80',
            )}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

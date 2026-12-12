import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

/**
 * Minimal accessible popover: a trigger button and a panel that closes on outside
 * click, Escape, or when `close()` is called from inside the panel.
 */
export function Popover({
  trigger,
  label,
  children,
  align = 'end',
  className,
  panelClassName,
}: {
  trigger: ReactNode
  label: string
  children: (close: () => void) => ReactNode
  align?: 'start' | 'end'
  className?: string
  panelClassName?: string
}) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const id = useId()
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])
  return (
    <div ref={ref} className={cn('relative', className)}>
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
        className="flex min-h-10 items-center gap-1.5 rounded-xl px-2.5 text-slate-700 outline-none transition-colors hover:bg-emerald-600/10 focus-visible:ring-[3px] focus-visible:ring-sidebar-primary/50"
      >
        {trigger}
      </button>
      {open && (
        <div
          id={id}
          role="dialog"
          aria-label={label}
          className={cn(
            'bg-card text-card-foreground animate-in fade-in-0 zoom-in-95 slide-in-from-top-1 absolute top-full z-40 mt-2 w-[min(22rem,calc(100vw-1.5rem))] rounded-2xl border p-3 shadow-xl',
            align === 'end' ? 'right-0' : 'left-0',
            panelClassName,
          )}
        >
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  )
}

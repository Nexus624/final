import * as React from 'react'
import { ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'

/**
 * Styled native <select>. Chosen over a custom dropdown on purpose: it opens the
 * phone's own picker on Android/iOS, is fully keyboard/screen-reader accessible
 * and renders Kannada with the system font.
 */
function NativeSelect({ className, children, ...props }: React.ComponentProps<'select'>) {
  return (
    <div className="relative">
      <select
        data-slot="native-select"
        className={cn(
          'border-input bg-white/90 text-card-foreground flex h-12 w-full appearance-none rounded-xl border pr-11 pl-4 text-base shadow-xs outline-none',
          'focus-visible:border-ring focus-visible:ring-ring/40 focus-visible:ring-[3px]',
          'aria-invalid:border-destructive aria-invalid:ring-destructive/20 aria-invalid:ring-[3px]',
          className,
        )}
        {...props}
      >
        {children}
      </select>
      <ChevronDown className="text-muted-foreground pointer-events-none absolute top-1/2 right-4 size-5 -translate-y-1/2" aria-hidden />
    </div>
  )
}

export { NativeSelect }

import * as React from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center justify-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium w-fit whitespace-nowrap shrink-0 [&>svg]:size-3 [&>svg]:pointer-events-none',
  {
    variants: {
      variant: {
        default: 'border-transparent bg-primary text-primary-foreground',
        secondary: 'border-transparent bg-secondary text-secondary-foreground',
        destructive: 'border-transparent bg-destructive/10 text-destructive',
        outline: 'text-card-foreground',
        sun: 'border-transparent bg-sun/25 text-sun-foreground',
        success: 'border-transparent bg-success/15 text-[oklch(0.42_0.12_150)]',
        warning: 'border-transparent bg-warning/20 text-[oklch(0.45_0.11_65)]',
        // Data-provenance badges — used everywhere data is shown.
        observed: 'border-data-observed/30 bg-data-observed/10 text-data-observed',
        forecast: 'border-data-forecast/30 bg-data-forecast/10 text-[oklch(0.42_0.12_150)]',
        simulated: 'border-data-simulated/40 bg-data-simulated/15 text-[oklch(0.45_0.11_60)]',
        synthetic: 'border-data-synthetic/30 bg-data-synthetic/10 text-data-synthetic uppercase tracking-wide',
      },
    },
    defaultVariants: { variant: 'default' },
  },
)

function Badge({
  className,
  variant,
  asChild = false,
  ...props
}: React.ComponentProps<'span'> & VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'span'
  return <Comp data-slot="badge" className={cn(badgeVariants({ variant }), className)} {...props} />
}

// eslint-disable-next-line react-refresh/only-export-components
export { Badge, badgeVariants }

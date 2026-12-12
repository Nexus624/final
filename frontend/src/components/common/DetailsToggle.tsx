import { ChevronDown } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useDetails } from '@/context/DetailsContext'
import { cn } from '@/lib/utils'

/** Expands technical details (accuracy tables, rules, ranges) on the current page. */
export function DetailsToggle() {
  const { t } = useTranslation()
  const { showDetails, setShowDetails } = useDetails()
  return (
    <button
      type="button"
      aria-pressed={showDetails}
      onClick={() => setShowDetails(!showDetails)}
      className="glass-dark inline-flex min-h-10 items-center gap-2 rounded-xl border px-3 text-sm font-semibold text-slate-800 outline-none hover:bg-white/80 focus-visible:ring-[3px] focus-visible:ring-sidebar-primary/50"
    >
      {showDetails ? t('common.hideDetails') : t('common.showDetails')}
      <ChevronDown className={cn('size-4 transition-transform', showDetails && 'rotate-180')} aria-hidden />
    </button>
  )
}

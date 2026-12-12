import { Languages } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { LANGUAGE_NATIVE_NAMES, SUPPORTED_LANGUAGES, isLanguage, setLanguage, type Language } from '@/i18n'
import { cn } from '@/lib/utils'

interface LanguageSwitcherProps {
  tone?: 'dark' | 'light'
  size?: 'sm' | 'lg'
  className?: string
}

/**
 * Language menu for all seven languages. Each option is written in its own script so a
 * farmer can find their language whatever language is active. A native <select> opens
 * the phone's own picker and is fully keyboard / screen-reader accessible.
 */
export function LanguageSwitcher({ tone = 'dark', size = 'sm', className }: LanguageSwitcherProps) {
  const { t, i18n } = useTranslation()
  const current = (isLanguage(i18n.language) ? i18n.language : 'en') as Language
  return (
    <label className={cn('relative inline-flex items-center', className)}>
      <Languages
        className={cn('pointer-events-none absolute left-2.5 size-4', tone === 'dark' ? 'text-slate-500' : 'text-muted-foreground')}
        aria-hidden
      />
      <select
        aria-label={t('language.switcherLabel')}
        value={current}
        onChange={(e) => isLanguage(e.target.value) && void setLanguage(e.target.value)}
        className={cn(
          'appearance-none rounded-xl border pr-3 pl-8 font-semibold outline-none focus-visible:ring-[3px] focus-visible:ring-sidebar-primary/50',
          size === 'lg' ? 'min-h-12 text-base' : 'min-h-10 text-sm',
          tone === 'dark' ? 'border-slate-200 bg-white/70 text-slate-900' : 'bg-white/90 text-card-foreground',
        )}
      >
        {SUPPORTED_LANGUAGES.map((lng) => (
          <option key={lng} value={lng} lang={lng}>
            {LANGUAGE_NATIVE_NAMES[lng]}
          </option>
        ))}
      </select>
    </label>
  )
}

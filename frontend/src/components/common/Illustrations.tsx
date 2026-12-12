import { useTranslation } from 'react-i18next'
import { BRAND, ILLUSTRATIONS } from '@/lib/assets'
import { cn } from '@/lib/utils'

export function FarmerAvatar({ className, decorative = false }: { className?: string; decorative?: boolean }) {
  const { t } = useTranslation()
  return (
    <img
      src={ILLUSTRATIONS.farmerPhoto}
      alt={decorative ? '' : t('assistant.title')}
      className={cn('size-16 shrink-0 rounded-full object-cover object-top shadow-md ring-2 ring-white select-none', className)}
      draggable={false}
    />
  )
}

export function FarmerFigure({ className }: { className?: string }) {
  return <img src={ILLUSTRATIONS.farmer} alt="" aria-hidden className={cn('select-none', className)} draggable={false} />
}

export function BrandLogoMark({ className }: { className?: string }) {
  const { t } = useTranslation()
  return <img src={BRAND.mark} alt={t('app.logoAlt')} className={cn('select-none', className)} draggable={false} />
}

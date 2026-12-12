import { BrandLogoMark } from '@/components/common/Illustrations'

/** Logo mark + name for dark surfaces (sidebar, mobile top bar). */
export function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className={`flex ${compact ? 'size-8' : 'size-9'} items-center justify-center rounded-lg bg-white p-1.5 shadow-sm ring-1 ring-slate-200/70`}>
        <BrandLogoMark className="size-full" />
      </span>
      <span className={`${compact ? 'hidden text-[15px] min-[400px]:inline' : 'text-[17px]'} font-semibold tracking-tight text-slate-900`}>
        Agri Intelligence
      </span>
    </div>
  )
}

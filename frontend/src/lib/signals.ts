import type { SignalAlert } from '@/types/market'

/** Params for the plain-language sentence of an alert (`signals.farmer.<type>`). */
export function farmerParams(a: Pick<SignalAlert, 'value' | 'market' | 'crop_id'>, cropName: (id: string) => string) {
  return {
    crop: cropName(a.crop_id),
    market: a.market,
    pct: a.value === null ? '—' : Math.abs(Math.round(a.value)).toString(),
  }
}

export const SEVERITY_STYLES: Record<SignalAlert['severity'], string> = {
  high: 'bg-red-100 text-red-800 border-red-200',
  medium: 'bg-amber-100 text-amber-900 border-amber-200',
  low: 'bg-slate-100 text-slate-700 border-slate-200',
}

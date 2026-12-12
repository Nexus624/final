import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { Search } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { NAV_ITEMS } from '@/config/navigation'
import { useMarket } from '@/context/MarketContext'
import { api } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { SearchResult } from '@/types/market'

interface Option {
  id: string
  group: 'pages' | 'crops' | 'states' | 'districts' | 'mandis'
  label: string
  hint?: string
  run: () => void
}

/** Autocomplete across pages, crops (any of the 7 languages), states, districts and mandis. */
export function GlobalSearch({ className }: { className?: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { cropName, setLocation } = useMarket()
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [result, setResult] = useState<SearchResult | null>(null)
  const listId = useId()
  const boxRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const term = q.trim()
    if (!term) return
    let cancelled = false
    const id = window.setTimeout(() => {
      api
        .search(term)
        .then((r) => !cancelled && setResult(r))
        .catch(() => !cancelled && setResult(null))
    }, 220)
    return () => {
      cancelled = true
      window.clearTimeout(id)
    }
  }, [q])

  useEffect(() => {
    const onDown = (e: MouseEvent) => boxRef.current && !boxRef.current.contains(e.target as Node) && setOpen(false)
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [])

  const options = useMemo<Option[]>(() => {
    const term = q.trim().toLowerCase()
    if (!term) return []
    const finish = (fn: () => void) => () => {
      fn()
      setOpen(false)
      setQ('')
    }
    const pages: Option[] = NAV_ITEMS.filter((n) => t(`nav.items.${n.key}.label`).toLowerCase().includes(term))
      .slice(0, 4)
      .map((n) => ({ id: `p-${n.key}`, group: 'pages', label: t(`nav.items.${n.key}.label`), run: finish(() => navigate(n.path)) }))
    const r = result && result.q.trim().toLowerCase() === term ? result : null
    if (!r) return pages
    return [
      ...pages,
      ...r.crops.map<Option>((c) => ({
        id: `c-${c.id}`,
        group: 'crops',
        label: cropName(c.id),
        hint: c.matched !== cropName(c.id) ? c.matched : t(`categories.${c.category}` as 'categories.cereals'),
        run: finish(() => navigate(`/mandi-prices?crop=${c.id}`)),
      })),
      ...r.states.map<Option>((s) => ({
        id: `s-${s.code}`,
        group: 'states',
        label: s.name,
        hint: t(s.type === 'ut' ? 'location.ut' : 'location.stateOne'),
        run: finish(() => {
          setLocation({ state_code: s.code, district: null, market_key: null, market_name: null })
          navigate('/mandi-prices')
        }),
      })),
      ...r.districts.map<Option>((d) => ({
        id: `d-${d.state_code}-${d.name}`,
        group: 'districts',
        label: d.name,
        hint: d.state,
        run: finish(() => {
          setLocation({ state_code: d.state_code, district: d.name, market_key: null, market_name: null })
          navigate('/mandi-prices')
        }),
      })),
      ...r.mandis.map<Option>((m) => ({
        id: `m-${m.key}`,
        group: 'mandis',
        label: m.name,
        hint: `${m.district}, ${m.state}`,
        run: finish(() => {
          setLocation({ state_code: m.state_code, district: m.district, market_key: m.key, market_name: m.name })
          navigate(`/mandi-prices?market=${encodeURIComponent(m.key)}`)
        }),
      })),
    ]
  }, [q, result, t, navigate, cropName, setLocation])

  const showList = open && q.trim().length > 0
  return (
    <div ref={boxRef} className={cn('relative', className)}>
      <label className="relative block">
        <span className="sr-only">{t('header.search')}</span>
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-500" aria-hidden />
        <input
          role="combobox"
          aria-expanded={showList}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={showList && options[active] ? `${listId}-${options[active].id}` : undefined}
          value={q}
          placeholder={t('header.searchPlaceholder')}
          onChange={(e) => {
            setQ(e.target.value)
            setOpen(true)
            setActive(0)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') {
              e.preventDefault()
              setActive((a) => Math.min(a + 1, options.length - 1))
            } else if (e.key === 'ArrowUp') {
              e.preventDefault()
              setActive((a) => Math.max(a - 1, 0))
            } else if (e.key === 'Enter' && options[active]) {
              e.preventDefault()
              options[active].run()
            } else if (e.key === 'Escape') setOpen(false)
          }}
          className="h-10 w-full rounded-xl border border-slate-200 bg-white/70 pr-3 pl-9 text-sm text-slate-900 outline-none placeholder:text-slate-500 focus-visible:bg-white focus-visible:ring-[3px] focus-visible:ring-sidebar-primary/50"
        />
      </label>
      {showList && (
        <ul
          id={listId}
          role="listbox"
          aria-label={t('header.search')}
          className="bg-card text-card-foreground absolute top-full right-0 left-0 z-40 mt-2 max-h-96 overflow-y-auto rounded-2xl border p-1.5 shadow-xl"
        >
          {options.length === 0 && <li className="text-muted-foreground px-3 py-3 text-sm">{t('header.noResults')}</li>}
          {options.map((o, i) => (
            <li
              key={o.id}
              id={`${listId}-${o.id}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault()
                o.run()
              }}
              onMouseEnter={() => setActive(i)}
              className={cn('flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm', i === active && 'bg-secondary')}
            >
              <span className="text-muted-foreground w-20 shrink-0 text-[11px] font-semibold uppercase">{t(`header.groups.${o.group}`)}</span>
              <span className="min-w-0 flex-1 truncate font-medium">{o.label}</span>
              {o.hint && <span className="text-muted-foreground truncate text-xs">{o.hint}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

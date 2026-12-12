import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import { AppRoutes, Providers } from '@/App'
import { NAV_ITEMS } from '@/config/navigation'
import i18n, { LANGUAGE_STORAGE_KEY, detectInitialLanguage } from '@/i18n'
import { api } from '@/lib/api'
import en from '@/locales/en.json'
import kn from '@/locales/kn.json'
import hi from '@/locales/hi.json'
import mr from '@/locales/mr.json'
import te from '@/locales/te.json'
import ta from '@/locales/ta.json'
import ml from '@/locales/ml.json'
// Real responses captured from the backend running on SYNTHETIC demo data (see README → Testing).
import hubCompareFx from '@/test/fixtures/hub_compare.json'
import hubPricesFx from '@/test/fixtures/hub_prices.json'
import hubSimulateFx from '@/test/fixtures/hub_simulate.json'
import hubCropsFx from '@/test/fixtures/hub_crops.json'
import hubOverviewFx from '@/test/fixtures/hub_overview.json'
import hubRegionsFx from '@/test/fixtures/hub_regions.json'
import hubSignalsFx from '@/test/fixtures/hub_signals.json'
import type { CompareResult, CropList, Overview, PricesResult, Region, SignalsResult, SimulateResult } from '@/types/market'

const LOCALES = { en, kn } as const

const healthy = {
  status: 'ok' as const,
  service: 'agri-intelligence-api',
  version: '0.2.0',
  environment: 'test',
  timestamp: new Date().toISOString(),
  uptime_seconds: 5,
  dependencies: [
    { name: 'analytics_stack', status: 'ok' as const, detail: 'pandas 3' },
    { name: 'database', status: 'ok' as const, detail: 'Local SQLite file connected' },
  ],
}

const never = <T,>() => new Promise<T>(() => {})

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Providers>
        <AppRoutes />
      </Providers>
    </MemoryRouter>,
  )
}

/** Simulate a market hub holding (SYNTHETIC) mandi records. */
function withHubData() {
  vi.mocked(api.overview).mockResolvedValue(hubOverviewFx as unknown as Overview)
  vi.mocked(api.marketSignals).mockResolvedValue(hubSignalsFx as unknown as SignalsResult)
  vi.mocked(api.marketPrices).mockResolvedValue(hubPricesFx as unknown as PricesResult)
}

const LOCALE_DATA = { en, kn, hi, mr, te, ta, ml }
/** The menu is labelled in whichever language is active, so accept any of the seven labels. */
const SWITCHER_NAMES = new Set(Object.values(LOCALE_DATA).map((l) => l.language.switcherLabel))
const switchTo = (lang: keyof typeof LOCALE_DATA) =>
  fireEvent.change(screen.getAllByRole('combobox', { name: (n) => SWITCHER_NAMES.has(n) })[0], { target: { value: lang } })

beforeEach(() => {
  vi.spyOn(api, 'health').mockResolvedValue(healthy)
  vi.spyOn(api, 'crops').mockResolvedValue(hubCropsFx as unknown as CropList)
  vi.spyOn(api, 'regions').mockResolvedValue(hubRegionsFx as unknown as { regions: Region[] })
  vi.spyOn(api, 'overview').mockResolvedValue({ has_data: false, records_total: 0 })
  vi.spyOn(api, 'marketSignals').mockImplementation(never)
  vi.spyOn(api, 'marketPrices').mockImplementation(never)
  vi.spyOn(api, 'marketForecast').mockImplementation(never)
  vi.spyOn(api, 'mandis').mockImplementation(never)
  vi.spyOn(api, 'sources').mockImplementation(never)
  vi.spyOn(api, 'syncRuns').mockImplementation(never)
  vi.spyOn(api, 'signalRules').mockImplementation(never)
  vi.spyOn(api, 'districts').mockImplementation(never)
  vi.spyOn(api, 'marketHistory').mockImplementation(never)
})
afterEach(() => vi.restoreAllMocks())

describe('navigation', () => {
  it('lists all 11 sections with working links', async () => {
    renderAt('/')
    const nav = screen.getAllByRole('navigation', { name: en.nav.groups.main })[0]
    expect(NAV_ITEMS).toHaveLength(11)
    for (const item of NAV_ITEMS) {
      expect(within(nav).getByRole('link', { name: en.nav.items[item.key].label })).toHaveAttribute('href', item.path)
    }
    expect(await screen.findAllByText(en.status.apiOnline)).not.toHaveLength(0)
  })

  it('has no Farmer / Advanced mode switch any more', () => {
    renderAt('/')
    expect(screen.queryByRole('button', { name: 'Advanced' })).not.toBeInTheDocument()
    expect(screen.queryByRole('radiogroup', { name: /view/i })).not.toBeInTheDocument()
  })

  it.each(['en', 'kn'] as const)('every page renders its heading in %s', async (lang) => {
    await act(() => i18n.changeLanguage(lang))
    for (const item of NAV_ITEMS) {
      const { unmount } = renderAt(item.path)
      const expected = item.key === 'home' ? LOCALES[lang].dashboard.title : LOCALES[lang].nav.items[item.key].label
      expect(await screen.findByRole('heading', { level: 1, name: expected })).toBeInTheDocument()
      unmount()
    }
  }, 30000)

  it.each([
    ['/recommendations', 'bestMarket'],
    ['/market-prices', 'mandiPrices'],
    ['/alerts', 'marketSignals'],
    ['/supply-demand', 'marketSignals'],
    ['/data', 'dataSources'],
    ['/advanced', 'pricePrediction'],
  ] as const)('redirects the old address %s to the all-India page', async (from, key) => {
    renderAt(from)
    expect(await screen.findByRole('heading', { level: 1, name: en.nav.items[key].label })).toBeInTheDocument()
  })

  it('shows a 404 page for unknown routes', () => {
    renderAt('/does-not-exist')
    expect(screen.getByRole('heading', { name: en.notFound.title })).toBeInTheDocument()
  })
})

describe('language switcher', () => {
  it('offers all seven languages, switches instantly and persists the choice', async () => {
    renderAt('/')
    const select = screen.getAllByRole('combobox', { name: en.language.switcherLabel })[0]
    expect(within(select).getAllByRole('option').map((o) => o.textContent)).toEqual(['English', 'ಕನ್ನಡ', 'हिन्दी', 'मराठी', 'తెలుగు', 'தமிழ்', 'മലയാളം'])
    expect(screen.getByRole('heading', { level: 1, name: en.dashboard.title })).toBeInTheDocument()
    await act(async () => switchTo('kn'))
    expect(screen.getByRole('heading', { level: 1, name: kn.dashboard.title })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: kn.nav.items.marketSignals.label }).length).toBeGreaterThan(0)
    expect(document.documentElement.lang).toBe('kn')
    expect(window.localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe('kn')
    expect(detectInitialLanguage()).toBe('kn')
    for (const lang of ['hi', 'mr', 'te', 'ta', 'ml'] as const) {
      await act(async () => switchTo(lang))
      const t = LOCALE_DATA[lang]
      expect(screen.getByRole('heading', { level: 1, name: t.dashboard.title }), lang).toBeInTheDocument()
      expect(screen.getAllByRole('link', { name: t.nav.items.bestMarket.label }).length, lang).toBeGreaterThan(0)
      expect(document.documentElement.lang).toBe(lang)
    }
    await act(async () => switchTo('en'))
    expect(screen.getByRole('heading', { level: 1, name: en.dashboard.title })).toBeInTheDocument()
  })
})

describe('Mandi Prices with no rows', () => {
  const emptyPrices = () =>
    vi.mocked(api.marketPrices).mockResolvedValue({ rows: [], total: 0, summary: (hubPricesFx as unknown as PricesResult).summary })

  it('explains that no data is stored yet and links to Data Sources', async () => {
    emptyPrices()
    renderAt('/mandi-prices')
    expect(await screen.findByText(en.dashboard.empty.title)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: new RegExp(en.dashboard.empty.cta) })).toHaveAttribute('href', '/data-sources')
    expect(screen.queryByText(en.mandi.table.emptyTitle)).not.toBeInTheDocument()
  })

  it('blames the filters when records exist', async () => {
    emptyPrices()
    vi.mocked(api.overview).mockResolvedValue(hubOverviewFx as unknown as Overview)
    renderAt('/mandi-prices')
    expect(await screen.findByText(en.mandi.table.emptyTitle)).toBeInTheDocument()
    expect(screen.queryByText(en.dashboard.empty.title)).not.toBeInTheDocument()
  })
})

describe('Best Market (all crops, all mandis)', () => {
  it('asks for a crop first and offers every crop in the crop master', async () => {
    renderAt('/best-market')
    expect(await screen.findByRole('heading', { name: en.bestMarket.chooseCrop })).toBeInTheDocument()
    const crop = screen.getByLabelText(en.filters.crop)
    expect(await within(crop).findByRole('option', { name: /Coriander Leaves/ })).toBeInTheDocument()
    expect(within(crop).getAllByRole('option').length).toBeGreaterThan(100)
  })

  it('compares the mandis that reported the crop by what the farmer keeps', async () => {
    withHubData()
    const compare = vi.spyOn(api, 'marketCompare').mockResolvedValue(hubCompareFx as unknown as CompareResult)
    renderAt('/best-market?crop=tomato')
    const rows = (hubPricesFx as unknown as PricesResult).rows
    for (const r of rows) expect((await screen.findAllByText(r.market)).length).toBeGreaterThan(0)
    for (const [i, r] of rows.entries())
      fireEvent.change(screen.getByLabelText(en.mandi.net.distanceFor.replace('{{market}}', r.market)), { target: { value: String([30, 70, 400][i]) } })
    fireEvent.change(screen.getByLabelText(en.mandi.net.quantity), { target: { value: '20' } })
    await act(async () => fireEvent.click(screen.getByRole('button', { name: en.mandi.net.run })))
    expect(compare).toHaveBeenCalledWith(expect.objectContaining({ crop_id: 'tomato', quantity_qtl: 20 }))
    const best = (hubCompareFx as unknown as CompareResult).rows.find((r) => r.rank === 1)!
    expect(await screen.findByText(new RegExp(en.mandi.net.best.replace('{{market}}', best.market).replace('.', '\\.')))).toBeInTheDocument()
  })

  it('without records for the crop it says so and links to Data Sources (no invented prices)', async () => {
    vi.mocked(api.marketPrices).mockResolvedValue({ rows: [], total: 0, summary: (hubPricesFx as unknown as PricesResult).summary })
    renderAt('/best-market?crop=cashew')
    expect(await screen.findByText(/No recent .* prices in this area/)).toBeInTheDocument()
    expect(screen.queryByText(/₹\s?\d/)).not.toBeInTheDocument()
  })
})

describe('What-if', () => {
  it('runs a simulation for a mandi and labels the result as simulated', async () => {
    withHubData()
    const sim = vi.spyOn(api, 'marketSimulate').mockResolvedValue(hubSimulateFx as unknown as SimulateResult)
    renderAt('/what-if?crop=tomato')
    const run = await screen.findByRole('button', { name: en.simulation.run }, { timeout: 3000 }).catch((e) => {
      screen.debug(undefined, 4000)
      throw e
    })
    await act(async () => fireEvent.click(run))
    expect(sim).toHaveBeenCalledWith(expect.objectContaining({ crop_id: 'tomato', arrival_change_pct: 30 }))
    expect(await screen.findByText(en.simulation.label)).toBeInTheDocument()
  })
})

describe('market dashboard', () => {
  it('without records it explains how to add real data and shows no prices', async () => {
    renderAt('/')
    expect(await screen.findByText(en.dashboard.empty.title)).toBeInTheDocument()
    expect(screen.queryByText(/₹\s?\d/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: new RegExp(en.dashboard.empty.cta) })).toHaveAttribute('href', '/data-sources')
  })

  it('shows reported prices, freshness, alerts and the demo-data label', async () => {
    withHubData()
    renderAt('/')
    const o = hubOverviewFx as unknown as Overview
    expect(await screen.findByText(en.dashboard.kpi.markets)).toBeInTheDocument()
    expect(screen.getAllByText(en.dataKind.synthetic).length).toBeGreaterThan(0)
    expect(screen.getAllByText(o.best_prices![0].market).length).toBeGreaterThan(0)
    const alerts = (hubSignalsFx as unknown as SignalsResult).alerts
    expect(alerts.length).toBeGreaterThan(0)
    expect((await screen.findAllByText(en.signals.types[alerts[0].type])).length).toBeGreaterThan(0)
    expect(screen.getAllByText(en.signals.why).length).toBeGreaterThan(0)
    expect(api.overview).toHaveBeenCalled()
  })
})

describe('honest data display', () => {
  it('with demo records the mandi price table carries the demo label', async () => {
    withHubData()
    renderAt('/mandi-prices?crop=tomato')
    expect(await screen.findAllByText(en.dataKind.synthetic)).not.toHaveLength(0)
  })
})

describe('My Crops', () => {
  it('saves any crop on the device and opens the other pages with it', async () => {
    withHubData()
    const { unmount } = renderAt('/my-crops')
    expect(await screen.findByText(en.myCrops.emptyTitle)).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(en.myCrops.search), { target: { value: 'tom' } })
    fireEvent.click(await screen.findByRole('button', { name: 'Tomato' }))
    expect(screen.getByText(en.myCrops.saved)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tomato' })).toHaveAttribute('aria-pressed', 'true')
    expect((await screen.findAllByText((hubPricesFx as unknown as PricesResult).rows[0].market, { exact: false })).length).toBeGreaterThan(0)
    unmount()

    renderAt('/best-market')
    expect(await screen.findByLabelText(en.filters.crop)).toHaveValue('tomato')
  })
})

describe('backend health', () => {
  it('shows live health details, translated', async () => {
    renderAt('/settings')
    expect(await screen.findByText('0.2.0', {}, { timeout: 3000 })).toBeInTheDocument()
    expect(screen.getByText(en.health.deps.database)).toBeInTheDocument()
    expect(screen.getByText('Local SQLite file connected')).toBeInTheDocument()
    await act(async () => switchTo('kn'))
    expect(screen.getByText(kn.health.deps.database)).toBeInTheDocument()
  })

  it('keeps retrying while the server is starting and reloads data once it is online', async () => {
    vi.mocked(api.health).mockRejectedValueOnce(new Error('Network down'))
    renderAt('/')
    expect(await screen.findAllByText(en.status.apiOffline)).not.toHaveLength(0)
    expect(await screen.findAllByText(en.status.apiOnline, {}, { timeout: 6000 })).not.toHaveLength(0)
    await vi.waitFor(() => expect(api.crops).toHaveBeenCalledTimes(2))
  }, 10000)

  it('shows a translated error state when the backend is unreachable', async () => {
    vi.mocked(api.health).mockRejectedValue(new Error('Network down'))
    renderAt('/settings')
    expect(await screen.findByText(en.health.unreachable)).toBeInTheDocument()
    expect(screen.getAllByText(en.status.apiOffline).length).toBeGreaterThan(0)
    await act(async () => switchTo('kn'))
    expect(screen.getByText(kn.health.unreachable)).toBeInTheDocument()
  })
})

import axios, { AxiosError } from 'axios'
import i18n from 'i18next'
import { env } from '@/config/env'
import type { ApiErrorBody, HealthResponse } from '@/types/api'
import type {
  ChatContext,
  ChatResponse,
  ChatTurn,
  CompareRequest,
  CompareResult,
  CropDetail,
  CropList,
  DistanceRequest,
  DistanceResult,
  HistorySeries,
  ImportResult,
  Mandi,
  MarketForecast,
  Overview,
  PricesResult,
  Region,
  SearchResult,
  SignalRules,
  SignalsResult,
  SimulateRequest,
  SimulateResult,
  SourcesResult,
  SyncRun,
} from '@/types/market'

/** Area filter shared by the market-hub endpoints (null/undefined values are dropped). */
export interface AreaFilter {
  crop_id?: string | null
  state_code?: string | null
  district?: string | null
  market_key?: string | null
}

const clean = (o: Record<string, unknown>) =>
  Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null && v !== undefined && v !== ''))

/** Shared Axios instance — every backend call goes through here. */
export const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  // Forecasts are computed on first request (model backtests); allow time for a cold server.
  timeout: 90_000,
  headers: { Accept: 'application/json' },
})

/**
 * Language-neutral description of a failed request. Components translate it with
 * `t(error.key, error.params)`, so error text follows the selected language.
 */
export interface ApiErrorInfo {
  key: string
  params?: Record<string, string | number>
  /** Machine-readable server code, e.g. "no_dataset". */
  code?: string
  details?: unknown
  /** Original English message from the server, shown only as technical detail. */
  serverMessage?: string
}

export function describeError(err: unknown): ApiErrorInfo {
  if (err instanceof AxiosError) {
    const body = err.response?.data as Partial<ApiErrorBody> | undefined
    const code = body?.error?.code
    const details = body?.error?.details
    if (code && i18n.exists(`errors.codes.${code}`)) {
      const params: Record<string, string> = {}
      if (details && typeof details === 'object' && 'missing' in details && Array.isArray(details.missing)) {
        params.missing = (details.missing as string[]).join(', ')
      }
      return { key: `errors.codes.${code}`, params, code, details, serverMessage: body?.error?.message }
    }
    if (err.code === 'ECONNABORTED') return { key: 'errors.timeout' }
    if (!err.response) return { key: 'errors.network', serverMessage: `${env.apiBaseUrl} unreachable` }
    return { key: 'errors.http', params: { status: err.response.status }, code, serverMessage: body?.error?.message }
  }
  return { key: 'errors.unknown', serverMessage: err instanceof Error ? err.message : undefined }
}

const get = async <T,>(url: string, params?: object) =>
  (await apiClient.get<T>(url, { params: params ? clean(params as Record<string, unknown>) : undefined, paramsSerializer: { indexes: null } })).data

export const api = {
  health: () => get<HealthResponse>('/health'),

  // ---- Pan-India market hub ----
  crops: () => get<CropList>('/crops'),
  crop: (id: string) => get<CropDetail>(`/crops/${encodeURIComponent(id)}`),
  regions: () => get<{ regions: Region[] }>('/regions'),
  districts: (stateCode: string) =>
    get<{ state_code: string; districts: { name: string; markets: number }[] }>(`/regions/${stateCode}/districts`),
  pincode: (pin: string) =>
    get<{ pincode: string; district: string; state: string; state_code: string | null; offices: string[] }>(`/regions/pincode/${pin}`),
  mandis: (f: { state_code?: string | null; district?: string | null; q?: string; limit?: number } = {}) =>
    get<{ mandis: Mandi[]; count: number }>('/mandis', f),
  marketPrices: (f: AreaFilter & { variety?: string | null; on?: string | null; limit?: number }) =>
    get<PricesResult>('/market-data/prices', f),
  marketHistory: (crop_id: string, market_keys: string[], days = 180, variety?: string | null) =>
    get<{ crop_id: string; series: HistorySeries[] }>('/market-data/history', { crop_id, market_keys, days, variety }),
  marketSignals: (f: AreaFilter) => get<SignalsResult>('/market-data/signals', f),
  marketForecast: (crop_id: string, market_key: string, horizon = 7) =>
    get<MarketForecast>('/market-data/forecast', { crop_id, market_key, horizon }),
  marketDistances: async (body: DistanceRequest) =>
    (await apiClient.post<DistanceResult>('/market-data/distances', clean({ ...body }), { timeout: 120_000 })).data,
  marketCompare: async (body: CompareRequest) => (await apiClient.post<CompareResult>('/market-data/compare', body)).data,
  marketSimulate: async (body: SimulateRequest) => (await apiClient.post<SimulateResult>('/market-data/simulate', body)).data,
  overview: (f: AreaFilter) => get<Overview>('/market-data/overview', f),
  signalRules: () => get<SignalRules>('/market-data/rules'),
  saveSignalRules: async (r: SignalRules) => (await apiClient.put<SignalRules>('/market-data/rules', r)).data,
  search: (q: string) => get<SearchResult>('/search', { q, limit: 6 }),

  // ---- Data sources ----
  sources: () => get<SourcesResult>('/sources'),
  syncRuns: () => get<{ runs: SyncRun[] }>('/sources/runs'),
  // A history load can page through tens of thousands of official records: allow up to 15 minutes.
  syncNow: async (body: {
    source?: string
    state?: string
    state_code?: string | null
    crop_id?: string | null
    commodity?: string
    market_key?: string | null
    force?: boolean
  }) =>
    (await apiClient.post<SyncRun>('/sources/sync', clean(body), { timeout: 900_000 })).data,
  importRecords: async (file: File, meta: { data_kind: 'observed' | 'synthetic'; source_note: string; price_unit: 'quintal' | 'kg' }) => {
    const fd = new FormData()
    fd.append('file', file)
    for (const [k, v] of Object.entries(meta)) fd.append(k, v)
    return (await apiClient.post<ImportResult>('/sources/import', fd)).data
  },
  loadSyntheticRecords: async (days = 240) =>
    (await apiClient.post<{ inserted: number }>('/sources/synthetic', { days })).data,
  deleteRecords: async (kind: 'observed' | 'synthetic') =>
    (await apiClient.delete<{ deleted: number }>(`/sources/records/${kind}`)).data,

  // ---- Assistant ----
  assistantStatus: () => get<{ ai_configured: boolean; provider: string; model: string | null }>('/assistant/status'),
  chat: async (body: { message: string; language: string; history: ChatTurn[]; context: ChatContext }) =>
    (await apiClient.post<ChatResponse>('/assistant/chat', body)).data,

}

/** Types for the pan-India market hub, data sources and the assistant (mirrors backend responses). */

export type DataKind = 'observed' | 'synthetic'
export type FreshnessStatus = 'live' | 'today' | 'recent' | 'historical' | 'unavailable'

export interface Freshness {
  status: FreshnessStatus
  reported_date: string | null
  age_days: number | null
  retrieved_at: string | null
}

export interface CropInfo {
  id: string
  category: string
  names: Partial<Record<'en' | 'kn' | 'hi' | 'mr' | 'te' | 'ta' | 'ml', string>>
  aliases: string[]
  seasons: string[]
  shelf_life_days: number
  price_unit: string
  markets_with_records?: number
  last_reported?: string | null
}

export interface CropList {
  categories: string[]
  crops: CropInfo[]
  unmatched_commodities: [string, number][]
}

export interface CropDetail extends CropInfo {
  varieties: { name: string; records: number }[]
}

export interface Region {
  code: string
  name: string
  type: 'state' | 'ut'
  capital: string
  lat: number
  lon: number
  aliases: string[]
  markets: number
  districts: number
}

export interface Mandi {
  key: string
  name: string
  district: string
  state: string
  state_code: string | null
  lat: number | null
  lon: number | null
  coord_precision: string | null
  first_reported: string | null
  last_reported: string | null
  record_count: number
}

export interface PriceRow {
  market_key: string
  market: string
  district: string
  state: string
  state_code: string | null
  commodity: string
  crop_id: string | null
  variety: string
  grade: string
  date: string
  min_price: number | null
  max_price: number | null
  modal_price: number
  arrival_qtl: number | null
  traded_qtl: number | null
  price_unit: string
  price_unit_reported: string
  source: string
  data_kind: DataKind
  freshness: Freshness
  /** Set when the price is over 10x above/below the same crop's median that day (shown as reported). */
  price_flag?: 'unusual_high' | 'unusual_low' | null
}

export interface DataSummary {
  records: number
  data_kinds: DataKind[]
  sources: string[]
  latest_date: string | null
  freshness: Freshness
}

export interface PricesResult {
  rows: PriceRow[]
  summary: DataSummary
  total: number
  by_state?: { state_code: string | null; state: string; mandis: number; median_price: number | null; min_price: number | null; max_price: number | null }[]
  unusual_prices?: number
}

export interface HistoryPoint {
  date: string
  modal_price: number | null
  min_price: number | null
  max_price: number | null
  arrival_qtl: number | null
  traded_qtl: number | null
}

export interface HistorySeries {
  market_key: string
  market?: string
  district?: string
  state?: string
  available: boolean
  variety?: string
  data_kinds?: DataKind[]
  points: HistoryPoint[]
  freshness?: Freshness
}

export type SignalType =
  | 'excess_arrivals'
  | 'oversupply'
  | 'shortage'
  | 'price_drop'
  | 'price_rise'
  | 'volatility'
  | 'wastage_risk'

export interface SignalMetrics {
  last_date: string
  last_price: number | null
  recent_points: number
  baseline_points: number
  recent_window: [string, string]
  baseline_window: [string, string] | null
  baseline_price: number | null
  recent_price: number | null
  price_change_pct: number | null
  last_change_pct: number | null
  zscore: number | null
  volatility_cv_pct: number | null
  same_season_last_year_price: number | null
  supply_qtl_per_day: number | null
  normal_arrivals_qtl_per_day: number | null
  normal_arrivals_basis: 'same_season_last_year' | 'baseline_median' | null
  arrival_ratio: number | null
  traded_qtl_per_day: number | null
  estimated_demand_qtl_per_day: number | null
  demand_basis: 'observed_traded_quantity' | 'same_season_last_year' | 'baseline_median' | 'unavailable'
  estimated_surplus_qtl_per_day: number | null
  estimated_shortage_qtl_per_day: number | null
  status: 'surplus' | 'shortage' | 'balanced' | 'unknown'
  supply_share_in_state_pct: number | null
}

export interface MarketLocation {
  crop_id: string
  market_key: string
  market: string
  district: string
  state: string
  state_code: string | null
  variety: string
  data_kinds: DataKind[]
  freshness: Freshness
}

export type SignalMarket = MarketLocation & SignalMetrics

export interface SignalAlert extends MarketLocation {
  id: string
  type: SignalType
  severity: 'high' | 'medium' | 'low'
  basis: 'observed' | 'estimated'
  value: number | null
  threshold: number
  evidence: string[]
  metrics: SignalMetrics
}

export interface SignalRules {
  recent_days: number
  baseline_days: number
  min_baseline_points: number
  excess_arrival_ratio: number
  high_excess_arrival_ratio: number
  shortage_arrival_ratio: number
  severe_shortage_arrival_ratio: number
  price_move_pct: number
  zscore_threshold: number
  volatility_cv_pct: number
  perishable_shelf_days: number
  max_data_age_days: number
}

export interface SignalsResult {
  rules: SignalRules
  markets: SignalMarket[]
  alerts: SignalAlert[]
  summary: DataSummary
  has_arrivals?: boolean
  has_traded?: boolean
}

export interface Overview {
  has_data: boolean
  area_has_data?: boolean
  records_total: number
  crop_id?: string | null
  latest_date?: string
  freshness?: Freshness
  data_kinds?: DataKind[]
  markets_reporting?: number
  commodities_reporting?: number
  records_on_latest_date?: number
  states_reporting?: number
  states_total?: number
  price_trend?: { date: string; median_price: number; markets: number }[]
  arrival_trend?: { date: string; arrival_qtl: number; markets: number }[]
  best_prices?: PriceRow[]
  regional_activity?: { state_code: string | null; state: string; markets: number; commodities: number; records: number }[]
}

export interface CompareMarketInput {
  market_key: string
  distance_km?: number | null
  transport_cost_per_qtl?: number | null
}

export interface CompareRequest {
  crop_id: string
  variety?: string | null
  quantity_qtl: number
  markets: CompareMarketInput[]
  transport_rate_per_qtl_per_km: number
  other_expenses_per_qtl: number
  max_price_age_days: number
}

export interface CompareRow {
  market_key: string
  market: string
  district?: string
  state?: string
  available: boolean
  reason?: string
  variety?: string
  price?: number
  price_date?: string
  price_age_days?: number
  stale?: boolean
  data_kinds?: DataKind[]
  gross?: number
  transport_per_qtl?: number | null
  transport_total?: number | null
  transport_basis?: 'entered_cost' | 'distance_x_rate' | 'missing'
  other_expenses_total?: number
  net?: number | null
  net_per_qtl?: number | null
  rank?: number
}

export interface CompareResult {
  crop_id: string
  quantity_qtl: number
  rows: CompareRow[]
  ranking: string[]
  explanation: {
    best: string | null
    margin_over_next?: number
    next?: string
    highest_price_market?: string
    highest_price_net_loss?: number | null
  }
  missing_transport: string[]
}

export interface SyncRun {
  id: number
  source: string
  trigger: string
  status: 'running' | 'success' | 'partial' | 'failed' | 'skipped'
  started_at: string
  finished_at: string | null
  requests_made: number
  fetched: number
  inserted: number
  updated: number
  duplicates: number
  rejected: number
  source_updated_at: string | null
  error: string | null
  params: Record<string, unknown>
}

export interface SourceStatus {
  id: string
  name: string
  publisher: string
  url: string
  fields: string[]
  provides_arrivals: boolean
  access: 'api_key' | 'manual_upload' | 'not_integrated'
  configured: boolean
  last_run: SyncRun | null
  last_success: SyncRun | null
  latest_reported_date: string | null
  freshness: Freshness
  stale_warning: boolean
}

export interface SourcesResult {
  sources: SourceStatus[]
  scheduler: { running: boolean; interval_minutes: number; min_age_minutes: number }
  records_total: number
  data_kinds: DataKind[]
  today_ist: string
}

export interface ImportResult extends SyncRun {
  unmatched_commodities: string[]
  arrivals_included: number
}

export interface SearchResult {
  q: string
  crops: { id: string; category: string; names: CropInfo['names']; matched: string }[]
  states: Region[]
  districts: { state_code: string | null; state: string; name: string; markets: number }[]
  mandis: Mandi[]
}

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatContext {
  crop_id?: string | null
  market_key?: string | null
  state_code?: string | null
  district?: string | null
  intent?: string | null
}

export interface ChatResponse {
  lang: 'en' | 'kn' | 'hi' | 'mr' | 'te' | 'ta' | 'ml'
  intent: string
  kind: string
  // Shape depends on `kind`; rendered by the assistant widget.
  data: Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any
  sources: { source: string | null; data_kind: DataKind | null; latest_date: string | null }[]
  disclaimer: string | null
  context: ChatContext
  text: string | null
  ai: { configured: boolean; used: boolean; provider: string; error: string | null }
}

import type { ForecastResponse } from '@/types/analytics'

/** Forecast for one crop in one mandi (same model output as the workspace forecast). */
export type MarketForecast = Omit<ForecastResponse, 'dataset' | 'commodity' | 'market'> & {
  crop_id: string
  market_key: string
  variety: string
  data_kinds: DataKind[]
}

export interface SimulateRequest {
  crop_id: string
  market_key: string
  variety?: string | null
  arrival_change_pct: number
  quantity_qtl: number
  transport_cost_per_qtl: number
  other_expenses_per_qtl: number
  assumed_flexibility: number
}

interface SimMoney {
  price: number
  gross: number
  costs: number
  net: number
}

/** What-if output. Always SIMULATED: never shown as a forecast or as reported data. */
export interface SimulateResult {
  crop_id: string
  market_key: string
  market: string
  district: string
  state: string
  variety: string
  data_kinds: DataKind[]
  last_date: string
  base_arrivals_qtl: number | null
  scenario_arrivals_qtl: number | null
  arrival_change_pct: number
  flexibility: number
  flexibility_basis: 'estimated_from_history' | 'assumed'
  estimate: { usable: boolean; reason?: string; points: number; r2?: number; flexibility?: number }
  baseline: SimMoney
  scenario: SimMoney
  price_change_pct: number
  net_change: number
  curve: { arrival_change_pct: number; price: number }[]
  kind: 'simulated'
}

export interface DistanceRow {
  market_key: string
  available: boolean
  reason?: 'no_origin' | 'unknown_mandi' | 'no_coordinates' | 'same_district'
  straight_km?: number
  road_km_estimate?: number
  basis?: 'mandi' | 'district_centre'
}

export interface DistanceResult {
  origin_found: boolean
  origin_basis: 'device' | 'mandi' | 'district_centre' | null
  road_factor: number
  pincode_directory_configured: boolean
  markets: DistanceRow[]
}

export interface DistanceRequest {
  market_keys: string[]
  origin_lat?: number | null
  origin_lon?: number | null
  origin_market_key?: string | null
  origin_state_code?: string | null
  origin_district?: string | null
}

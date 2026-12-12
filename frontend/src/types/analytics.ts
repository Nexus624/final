/** Mirrors the backend analytics responses (backend/app/services/engine.py, api/routes/*). */
import type { CropId, LocationId, MarketId } from '@/config/catalog'

export type SourceType = 'observed' | 'synthetic'

export interface DatasetInfo {
  id: number
  name: string
  source_type: SourceType
  source_note: string
  date_min: string | null
  date_max: string | null
  created_at: string | null
}

export interface ImportIssue {
  line: number | null
  field: string | null
  code: string
  value: string | null
  severity: 'error' | 'warning'
}

export interface ImportReport {
  total_rows: number
  accepted_rows: number
  rejected_rows: number
  exact_duplicates_removed: number
  conflicting_duplicates: number
  imputed_prices: number
  imputed_arrivals: number
  missing_arrivals: number
  warnings: number
  column_mapping?: Record<string, string>
  ignored_columns?: string[]
  units: { price: { unit: string; source: string }; arrival: { unit: string; source: string } }
  conversions: { field: string; from_unit: string; to_unit: string; factor: number; rows: number }[]
  issue_counts: Record<string, number>
  issues: ImportIssue[]
  issues_truncated?: boolean
  date_min?: string | null
  date_max?: string | null
}

export interface DatasetSummary extends DatasetInfo {
  original_filename: string | null
  row_count: number
  rejected_count: number
  commodities: CropId[]
  markets: MarketId[]
  is_active: boolean
  report?: ImportReport
}

export interface DatasetList {
  active_id: number | null
  datasets: DatasetSummary[]
}

export interface PreviewRow {
  commodity: CropId
  market: MarketId
  date: string
  modal_price: number
  min_price: number | null
  max_price: number | null
  arrival_qtl: number | null
  price_imputed: boolean
  arrival_imputed: boolean
}

export interface PreviewResponse {
  report: ImportReport
  preview: PreviewRow[]
}

export interface ImportOptions {
  price_unit: 'auto' | 'quintal' | 'kg' | 'tonne'
  arrival_unit: 'auto' | 'quintal' | 'kg' | 'tonne'
  missing_price: 'reject' | 'interpolate'
  missing_arrival: 'keep_empty' | 'interpolate' | 'reject'
  duplicates: 'reject' | 'keep_first'
}

export interface LatestPrice {
  commodity: CropId
  market: MarketId
  date: string
  modal_price: number
  min_price: number | null
  max_price: number | null
  arrival_qtl: number | null
  previous_price: number | null
  previous_date: string | null
  avg_7d: number
  price_imputed: boolean
}

export interface PricesResponse {
  dataset: DatasetInfo
  prices: LatestPrice[]
}

export interface HistoryResponse {
  dataset: DatasetInfo
  commodity: CropId
  markets: MarketId[]
  points: ({ date: string } & Partial<Record<MarketId | `${MarketId}_arrival`, number | null>>)[]
}

export type ModelId = 'naive' | 'seasonal_naive' | 'moving_average' | 'arima' | 'random_forest'

export interface ModelScore {
  id: ModelId
  available: boolean
  mae?: number
  rmse?: number
  mape?: number
  is_baseline?: boolean
  beats_baseline?: boolean
  mae_improvement_pct?: number
}

export interface ForecastPoint {
  date: string
  price: number
  lower: number
  upper: number
}

export type Limitation =
  | 'not_guaranteed'
  | 'arrivals_held_constant'
  | 'baseline_selected'
  | 'gaps_filled'
  | 'short_history'
  | 'stale_data'
  | 'few_test_windows'
  | 'models_unavailable'

export interface ForecastResponse {
  dataset: DatasetInfo
  commodity: CropId
  market: MarketId
  horizon: number
  last_observed_date: string
  last_price: number
  history: { date: string; price: number; observed: boolean; arrival_qtl: number | null }[]
  forecast: ForecastPoint[]
  selected_model: ModelId
  baseline_model: ModelId
  models: ModelScore[]
  evaluation: { method: string; windows: number; horizon: number; test_points: number; test_start: string; test_end: string }
  interval_level: number
  data_quality: { days_used: number; filled_days: number; largest_gap_days: number }
  limitations: Limitation[]
}

export interface CompareMarket {
  market: MarketId
  available: boolean
  last_price?: number
  last_observed_date?: string
  end?: ForecastPoint
  change_pct?: number
  selected_model?: ModelId
  mae?: number
  rmse?: number
  baseline_mae?: number
  baseline_rmse?: number
  series?: { date: string; price: number }[]
}

export interface CompareResponse {
  dataset: DatasetInfo
  commodity: CropId
  horizon: number
  markets: CompareMarket[]
}

export type MarketStatus = 'surplus' | 'shortage' | 'balanced' | 'unknown'
export type DemandSource = 'configured' | 'same_season_last_year' | 'recent_median' | 'unavailable'
export type AlertType = 'excess_supply' | 'price_crash_risk' | 'wastage_risk' | 'shortage'
export type Severity = 'high' | 'medium' | 'low'

export interface IntelligenceRow {
  commodity: CropId
  market: MarketId
  last_date: string
  last_price: number
  supply_qtl_per_day: number | null
  demand_qtl_per_day: number | null
  demand_source: DemandSource
  ratio: number | null
  price_trend_pct: number | null
  expected_change_pct: number | null
  recent_days: number
  status: MarketStatus
}

export interface Alert {
  id: string
  rank: number
  commodity: CropId
  market: MarketId
  type: AlertType
  severity: Severity
  rule: string
  /** Numeric threshold of the rule that fired (ratio, or % for crash/wastage). */
  threshold: number
  values: Record<string, number | null>
}

export interface DetectionRules {
  recent_window_days: number
  baseline_window_days: number
  surplus_ratio: number
  high_surplus_ratio: number
  shortage_ratio: number
  severe_shortage_ratio: number
  crash_drop_pct: number
  wastage_storage_share: number
}

export interface IntelligenceResponse {
  dataset: DatasetInfo
  rows: IntelligenceRow[]
  alerts: Alert[]
  rules: DetectionRules
  shelf_life_days: Record<CropId, number>
  storage_capacity_qtl: Record<MarketId, number>
}

export interface ExpectedPrice {
  price: number
  lower: number | null
  upper: number | null
  source: 'observed' | 'forecast' | 'simulated'
  date: string
}

export interface RankedMarket {
  market: MarketId
  rank: number
  expected_price: ExpectedPrice
  road_km: number
  transport_cost_per_qtl: number
  transport_total: number
  gross_revenue: number
  net_revenue: number
  net_revenue_low: number | null
  net_revenue_high: number | null
  net_per_qtl: number
  forecast_available: boolean
  market_status: MarketStatus | null
  large_quantity: boolean
  avg_daily_arrival_qtl: number | null
}

export interface TransportAssumptions {
  rate_per_qtl_per_km: number
  handling_per_qtl: number
  road_factor: number
}

export interface RecommendationExplanation {
  recommended: MarketId
  highest_price_market: MarketId
  highest_price_is_recommended: boolean
  net_advantage: number | null
  runner_up: MarketId | null
  price_difference_vs_highest: number
  transport_saving_vs_highest: number
  uncertain: boolean
}

export interface RecommendationResponse {
  dataset?: DatasetInfo
  commodity: CropId
  quantity_qtl: number
  origin: LocationId
  sell_in_days: number
  transport_assumptions: TransportAssumptions
  formula: string
  markets: RankedMarket[]
  explanation: RecommendationExplanation
}

export interface RecommendationRequest {
  commodity: CropId
  quantity_qtl: number
  origin: LocationId
  sell_in_days: number
}

export interface SimulationRequest extends RecommendationRequest {
  arrival_change_pct: number
  demand_change_pct: number
  storage_change_pct: number
  transport_change_pct: number
  apply_to: 'all' | MarketId
}

export interface SimSide {
  supply: number | null
  demand: number | null
  ratio: number | null
  status: MarketStatus
  expected_price: ExpectedPrice
  alerts: AlertType[]
}

export interface SimulationMarket {
  market: MarketId
  affected: boolean
  price_flexibility: { value: number; source: 'estimated' | 'assumption'; samples: number; std_error?: number }
  original: SimSide
  simulated: SimSide
  price_change_pct: number
  storage_capacity_qtl: { original: number; simulated: number }
}

export interface SimulationResponse {
  dataset: DatasetInfo
  label: 'simulated'
  commodity: CropId
  scenario: SimulationRequest
  method: string
  markets: SimulationMarket[]
  recommendation: { original: RecommendationResponse; simulated: RecommendationResponse; changed: boolean }
  alerts: { original: Alert[]; simulated: Alert[] }
}

export interface AnalyticsMarket {
  market: MarketId
  days: number
  mean_price_90d: number
  min_price_90d: number
  max_price_90d: number
  volatility_pct: number | null
  cv_90d_pct: number
  price_arrival_correlation: number | null
  price_flexibility: { value: number; source: 'estimated' | 'assumption' }
  monthly_avg_price: Record<string, number>
  models: ModelScore[] | null
  selected_model: ModelId | null
  scatter: { arrival: number; price: number }[]
}

export interface AnalyticsResponse {
  dataset: DatasetInfo
  commodity: CropId
  markets: AnalyticsMarket[]
}

export interface Assumptions {
  transport: TransportAssumptions
  markets: Record<MarketId, { storage_capacity_qtl: number }>
  crops: Record<CropId, { shelf_life_days: number }>
  demand_qtl_per_day: Record<string, number | null>
  detection: DetectionRules
  simulation: { default_price_flexibility: number }
}

export interface Catalog {
  crops: { id: CropId; name: string }[]
  locations: { id: LocationId; name: string; lat: number; lon: number; is_market: boolean }[]
  markets: MarketId[]
  road_km: Record<LocationId, Record<MarketId, number>>
}

export interface ReportSummary {
  generated_at: string
  dataset: DatasetInfo
  commodity: CropId
  prices: LatestPrice[]
  forecasts: ({ market: MarketId; unavailable?: boolean } & Partial<{
    last_price: number
    last_observed_date: string
    forecast: ForecastPoint[]
    selected_model: ModelId
    mae: number
    rmse: number
    baseline_mae: number
    baseline_rmse: number
    evaluation: ForecastResponse['evaluation']
  }>)[]
  intelligence: IntelligenceRow[]
  alerts: Alert[]
  assumptions: { transport: TransportAssumptions; detection: DetectionRules }
}

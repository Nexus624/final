/** Mirrors backend `app/schemas/health.py`. Keep in sync. */
export type ComponentStatus = 'ok' | 'degraded' | 'not_configured' | 'error'

export interface DependencyHealth {
  name: string
  status: ComponentStatus
  detail: string
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  service: string
  version: string
  environment: string
  timestamp: string
  uptime_seconds: number
  dependencies: DependencyHealth[]
}

/** Standard error envelope returned by the backend for every handled error. */
export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown }
}

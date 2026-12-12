/**
 * Centralised access to build-time environment variables.
 * Only VITE_* variables are exposed to the browser — never put secrets here.
 */
export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
    'http://localhost:8000/api/v1',
} as const

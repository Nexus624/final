import { api } from '@/lib/api'
import { useApiQuery } from './useApiQuery'

export const useHealth = () => useApiQuery(api.health, [])

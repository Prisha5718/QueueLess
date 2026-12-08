import { request } from './api'
import type { Inbox } from './Notifications'
import type { TokenStatus } from './simulatorApi'

export type CustomerService = {
  id: string
  name: string
  description: string
  prediction_method?: string
  accepting: boolean
  waiting: number
  available_counters: number
  operating_counters: number
  estimated_wait_minutes: number | null
}

export type CustomerBranch = {
  id: string
  name: string
  location: string
  services: CustomerService[]
}

export type CustomerToken = {
  id: string
  number: string
  status: TokenStatus
  service_id: string
  service_name: string
  branch_name: string
  branch_location: string
  counter_name: string | null
  initial_wait_minutes?: number | null
  initial_prediction_method?: string | null
  position: number | null
  estimated_wait_minutes: number | null
  created_at: string
}

export type CustomerSnapshot = {
  organization_id: string
  organization_name: string
  branches: CustomerBranch[]
  active_tokens: CustomerToken[]
  history: CustomerToken[]
  history_truncated: boolean
}

export function customerApi(organization: string, accessToken: string, signal?: AbortSignal) {
  const base = '/organizations/' + encodeURIComponent(organization)
  const headers = { Authorization: `Bearer ${accessToken}` }
  return {
    snapshot: () => request<CustomerSnapshot>(base + '/customer', { headers, signal, cache: 'no-store' }),
    inbox: () => request<Inbox>(base + '/notifications', { headers, signal, cache: 'no-store' }),
    mark: (id?: string) => request<void>(base + '/notifications/' + (id ? encodeURIComponent(id) + '/read' : 'read-all'), {
      headers, signal, method: 'PUT',
    }),
    join: (service: string) => request<{ number: string }>(base + '/services/' + encodeURIComponent(service) + '/join', {
      headers, signal, method: 'POST',
    }),
    cancel: (id: string) => request<{ number: string }>(base + '/tokens/' + encodeURIComponent(id) + '/cancel', {
      headers, signal, method: 'POST',
    }),
  }
}

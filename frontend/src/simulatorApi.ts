import { request } from './api'

export type TokenStatus = 'waiting' | 'called' | 'in_service' | 'completed' | 'cancelled' | 'no_show'
export type CounterStatus = 'available' | 'reserved' | 'busy' | 'paused' | 'closed'
export type ServiceAction = 'start' | 'complete' | 'no-show'
export type AvailabilityAction = 'pause' | 'resume' | 'close' | 'reopen'

type AssignedToken = {
  id: string
  number: string
  service_id: string
  status: TokenStatus
}

export type SimulatorToken = AssignedToken & {
  counter_id: string | null
  position: number | null
  estimated_wait_minutes: number | null
}

export type Service = {
  id: string
  name: string
  description: string
  default_minutes: number
  waiting: number
  available_counters: number
  operating_counters: number
  accepting: boolean
}

export type Counter = {
  id: string
  name: string
  service_ids: string[]
  status: CounterStatus
  token: AssignedToken | null
}

export type Dashboard = {
  storage?: 'memory' | 'postgres'
  organization: { name: string; description: string }
  branch: { name: string; location: string }
  services: Service[]
  counters: Counter[]
  statistics: { tokens: Record<TokenStatus, number>; available_counters: number }
  events: {
    id: string
    kind: string
    timestamp: string
    service_id: string | null
    counter_id: string | null
    token_number: string | null
  }[]
}

function post<T>(path: string, data?: Record<string, string>) {
  return request<T>('/demo/simulator' + path, {
    method: 'POST',
    headers: data ? { 'Content-Type': 'application/json' } : undefined,
    body: data ? JSON.stringify(data) : undefined,
  })
}

export const simulatorApi = {
  dashboard: () => request<Dashboard>('/demo/simulator/dashboard'),
  token: (id: string) => request<SimulatorToken>('/demo/simulator/tokens/' + id),
  join: (service: string, participant: string) =>
    post<SimulatorToken>(`/services/${service}/join`, { participant_id: participant }),
  cancel: (token: string) => post<SimulatorToken>(`/tokens/${token}/cancel`),
  call: (counter: string, service: string) =>
    post<SimulatorToken | null>(`/counters/${counter}/call-next`, { service_id: service }),
  serve: (counter: string, token: string, action: ServiceAction) =>
    post<SimulatorToken>(`/counters/${counter}/service/${action}`, { token_id: token }),
  availability: (counter: string, action: AvailabilityAction) =>
    post<Counter>(`/counters/${counter}/availability/${action}`),
}

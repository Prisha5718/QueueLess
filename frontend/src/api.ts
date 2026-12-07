export const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

export type Token = {
  id: string
  number: string
  status: 'waiting' | 'cancelled'
  position: number | null
  estimated_wait_minutes: number | null
}

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message)
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(baseUrl + path, { ...init, signal: init?.signal ? AbortSignal.any([init.signal, AbortSignal.timeout(8000)]) : AbortSignal.timeout(8000) })
  } catch {
    throw new ApiError('The API is unavailable. Try refreshing in a moment.', 0)
  }
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => undefined)
  if (response.status === 503) {
    throw new ApiError('Queue storage is unavailable. Please try again later.', 503)
  }
  if (response.status >= 500 || body === undefined) {
    throw new ApiError('The API is unavailable. Try refreshing in a moment.', response.status)
  }
  if (!response.ok) {
    throw new ApiError(typeof body?.detail === 'string' ? body.detail : 'The request failed.', response.status)
  }
  return body as T
}

export const api = {
  health: () => request<{ status: 'ok'; environment: string; storage?: 'postgres' }>('/health'),
  salonSnapshot: (id: string | null) => request<{ waiting: number; counters: number; token: Token | null }>(
    '/demo/queue/snapshot' + (id ? '?token_id=' + encodeURIComponent(id) : ''),
  ),
  join: (participantId: string) => request<Token>('/demo/queue/join', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ participant_id: participantId }),
  }),
  cancel: (id: string) => request<Token>('/demo/tokens/' + id + '/cancel', { method: 'POST' }),
}

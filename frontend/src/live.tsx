import { useEffect, useRef, useState } from 'react'
import { baseUrl } from './api'

type Role = 'customer' | 'operator' | 'organization_admin'
type Connection = 'Connecting' | 'Live' | 'Reconnecting' | 'Offline' | 'Access unavailable'

export function useLive(organization: string, token: string, role: Role, refresh: () => void, clear: () => void, retrySnapshot: () => boolean) {
  const [state, setState] = useState<Connection>('Connecting')
  const callbacks = useRef({ refresh, clear, retrySnapshot })
  callbacks.current = { refresh, clear, retrySnapshot }

  useEffect(() => {
    let dead = false
    let stopped = false
    let attempt = 0
    let connection: AbortController | undefined
    let retry: number | undefined
    let refreshTimer: number | undefined

    function invalidate() {
      if (!dead && !stopped && refreshTimer === undefined) {
        refreshTimer = window.setTimeout(() => {
          refreshTimer = undefined
          if (!dead && !stopped) callbacks.current.refresh()
        }, 120)
      }
    }

    function deny() {
      stopped = true
      setState('Access unavailable')
      callbacks.current.clear()
      connection?.abort()
    }

    async function connect() {
      if (dead || stopped || !navigator.onLine) return
      const controller = new AbortController()
      connection = controller
      setState(attempt ? 'Reconnecting' : 'Connecting')
      let heartbeat: number | undefined
      function resetHeartbeat() {
        clearTimeout(heartbeat)
        heartbeat = window.setTimeout(() => controller.abort(), 25_000)
      }
      resetHeartbeat()
      try {
        const response = await fetch(baseUrl + '/organizations/' + encodeURIComponent(organization) + '/events/' + role, {
          headers: { Authorization: 'Bearer ' + token, Accept: 'text/event-stream' },
          signal: controller.signal, cache: 'no-store',
        })
        if (dead || controller.signal.aborted) return
        if ([401, 403, 404].includes(response.status)) {
          deny()
          return
        }
        if (!response.ok || !response.body) throw new Error('Live updates unavailable')
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
        let buffer = ''
        try {
          while (!dead && !controller.signal.aborted) {
            const { value, done } = await reader.read()
            if (done || dead || controller.signal.aborted) break
            resetHeartbeat()
            buffer += value
            if (buffer.length > 16_384) throw new Error('Live message too large')
            const frames = buffer.split('\n\n')
            buffer = frames.pop() ?? ''
            for (const frame of frames) {
              const event = frame.split('\n').find(line => line.startsWith('event: '))?.slice(7)
              if (event === 'expired' || event === 'revoked') {
                deny()
                return
              }
              if (event === 'ready') {
                attempt = 0
                setState('Live')
              }
              if (event === 'ready' || event === 'changed' || (frame.startsWith(':') && callbacks.current.retrySnapshot())) invalidate()
            }
          }
        } finally {
          // Abort releases the reader and server subscription when a session is replaced.
          controller.abort()
          reader.releaseLock()
        }
      } catch {
        // A disconnected or unavailable stream is recovered below.
      } finally {
        controller.abort()
        clearTimeout(heartbeat)
        if (!dead && !stopped && connection === controller) {
          if (!navigator.onLine) setState('Offline')
          else {
            setState('Reconnecting')
            const delay = Math.min(20_000, 800 * 2 ** Math.min(attempt++, 5))
            retry = window.setTimeout(() => void connect(), delay + Math.random() * 500)
          }
        }
      }
    }

    const onOffline = () => {
      if (stopped) return
      clearTimeout(retry)
      connection?.abort()
      setState('Offline')
    }
    const onOnline = () => {
      if (stopped) return
      clearTimeout(retry)
      connection?.abort()
      void connect()
    }
    const onVisible = () => {
      if (document.visibilityState === 'visible' && !stopped && navigator.onLine) invalidate()
    }

    setState(navigator.onLine ? 'Connecting' : 'Offline')
    window.addEventListener('offline', onOffline)
    window.addEventListener('online', onOnline)
    document.addEventListener('visibilitychange', onVisible)
    void connect()
    return () => {
      dead = true
      clearTimeout(retry)
      clearTimeout(refreshTimer)
      connection?.abort()
      window.removeEventListener('offline', onOffline)
      window.removeEventListener('online', onOnline)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [organization, token, role])

  return state
}

export function LiveStatus({ state, synced, stale }: { state: Connection; synced: number | null; stale: boolean }) {
  return <p className="live-status">
    <span role="status"><strong>{state}</strong>
      {(state !== 'Live' || stale) && <> · Updates may be delayed. Manual refresh is available.</>}
    </span>
    {synced !== null && <> · Synced <time dateTime={new Date(synced).toISOString()}>{new Date(synced).toLocaleTimeString()}</time></>}
  </p>
}

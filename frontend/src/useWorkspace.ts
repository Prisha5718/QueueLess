import { useEffect, useRef, useState } from 'react'
import { ApiError } from './api'
import { useLive } from './live'

type Role = 'customer' | 'operator' | 'organization_admin'

export function useWorkspace<T>(organization: string, token: string, role: Role, read: (signal: AbortSignal) => Promise<T>) {
  const [data, setData] = useState<T | null>(null)
  const [busy, setBusy] = useState(true)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [synced, setSynced] = useState<number | null>(null)
  const active = useRef<{ controller: AbortController; interactive: boolean } | null>(null)
  const pending = useRef(false)
  const stale = useRef(false)
  const mounted = useRef(false)

  function clear() {
    active.current?.controller.abort()
    active.current = null
    pending.current = false
    setBusy(false)
    setData(null)
    setNotice('')
    setSynced(null)
    setError('Your access could not be verified. Refresh or return to your account.')
  }

  async function run(action?: (signal: AbortSignal) => Promise<string | void>, background = false) {
    if (!mounted.current) return
    if (active.current) {
      if (background) {
        pending.current = true
        return
      }
      if (active.current.interactive) return
      active.current.controller.abort()
    }
    const controller = new AbortController()
    const { signal } = controller
    active.current = { controller, interactive: !background }
    if (!background) {
      setBusy(true)
      setNotice('')
      setError('')
    }
    let actionError = ''
    let message: string | void = undefined
    try {
      if (action) {
        try { message = await action(signal) }
        catch (failure) {
          if (!(failure instanceof ApiError) || ![404, 409, 422].includes(failure.status)) throw failure
          actionError = failure.message
        }
      }
      if (signal.aborted) return
      const next = await read(signal)
      if (signal.aborted) return
      setData(next)
      setSynced(Date.now())
      if (!background || stale.current) setError(actionError)
      stale.current = false
      if (message) setNotice(message)
    } catch (failure) {
      if (signal.aborted) return
      const forbidden = failure instanceof ApiError && [401, 403, 404].includes(failure.status)
      if (forbidden) {
        setData(null)
        setNotice('')
        setSynced(null)
      }
      stale.current = true
      setError(failure instanceof ApiError ? failure.message : 'The workspace could not be refreshed. Please retry.')
    } finally {
      if (!signal.aborted) {
        active.current = null
        setBusy(false)
        if (pending.current) {
          pending.current = false
          void run(undefined, true)
        }
      }
    }
  }

  const connection = useLive(organization, token, role, () => void run(undefined, true), clear, () => stale.current)
  useEffect(() => {
    mounted.current = true
    setData(null)
    setSynced(null)
    void run()
    return () => {
      mounted.current = false
      pending.current = false
      active.current?.controller.abort()
      active.current = null
    }
  }, [organization, token, role])

  return { data, busy, notice, error, synced, connection, run }
}

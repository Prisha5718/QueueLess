import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { ApiError, request } from './api'
import { useAuth } from './Auth'
import './staff.css'

export type StaffRole = 'operator' | 'organization_admin'
export type StaffRequest = <T>(path: string, method?: string, body?: object) => Promise<T>

export function StaffDashboard<T>({ role, children }: {
  role: StaffRole
  children: (data: T, busy: boolean, mutate: (action: (api: StaffRequest) => Promise<unknown>) => void,
    profileId: string) => ReactNode
}) {
  const { session, loading, profile, error, retry } = useAuth()
  if (!loading && !session) return <Navigate to="/login" replace />
  const organizations = profile?.memberships.filter(org => org.roles.includes(role)) ?? []
  const title = role === 'operator' ? 'Operator dashboard' : 'Organization administration'
  return <main className="shell staff-page" id="main">
    <Link className="text-link" to="/account">← Back to account</Link>
    <h1>{title}</h1>
    {loading && <p role="status">Verifying your access…</p>}
    {error && <div role="alert">{error} <button className="button outline" onClick={retry}>Retry</button></div>}
    {profile && !organizations.length && <p>This area requires an explicit {role === 'operator' ? 'operator' : 'administrator'} membership.</p>}
    {profile && session && organizations.length > 0 &&
      <StaffOrganizations<T> key={profile.id + ':' + role} organizations={organizations} token={session.access_token}
        endpoint={role === 'operator' ? '/operator' : '/admin'}>
        {(data, busy, mutate) => children(data, busy, mutate, profile.id)}
      </StaffOrganizations>}
  </main>
}

type Render<T> = (data: T, busy: boolean, mutate: (action: (api: StaffRequest) => Promise<unknown>) => void) => ReactNode

function StaffOrganizations<T>({ organizations, token, endpoint, children }: {
  organizations: { id: string; name: string }[]; token: string; endpoint: string; children: Render<T>
}) {
  const [selected, select] = useState('')
  const organization = organizations.find(org => org.id === selected) ?? organizations[0]
  return <>
    <label className="staff-field staff-org">Organization
      <select value={organization.id} onChange={event => select(event.target.value)}>
        {organizations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
      </select>
    </label>
    <StaffWorkspace<T> key={organization.id} organization={organization.id} token={token} endpoint={endpoint}>
      {children}
    </StaffWorkspace>
  </>
}

function StaffWorkspace<T>({ organization, token, endpoint, children }: {
  organization: string; token: string; endpoint: string; children: Render<T>
}) {
  const [data, setData] = useState<T | null>(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const current = useRef<AbortController | null>(null)
  const pending = useRef(false)

  function apiFor(signal: AbortSignal): StaffRequest {
    return (path, method = 'GET', body) => request('/organizations/' + encodeURIComponent(organization) + path, {
      method, signal, cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token, ...(body && { 'Content-Type': 'application/json' }) },
      ...(body && { body: JSON.stringify(body) }),
    })
  }

  async function run(controller: AbortController, action?: (api: StaffRequest) => Promise<unknown>) {
    if (pending.current || controller.signal.aborted) return
    pending.current = true
    setBusy(true)
    setNotice('')
    setError('')
    const api = apiFor(controller.signal)
    let actionError = ''
    try {
      if (action) {
        try { await action(api) }
        catch (failure) {
          if (!(failure instanceof ApiError) || ![404, 409, 422].includes(failure.status)) throw failure
          actionError = failure.message
        }
      }
      if (controller.signal.aborted) return
      const next = await api<T>(endpoint)
      if (controller.signal.aborted) return
      setData(next)
      setError(actionError)
      if (action && !actionError) setNotice('Changes saved.')
    } catch (failure) {
      if (!controller.signal.aborted) {
        setData(null)
        setError(failure instanceof ApiError ? failure.message : 'The workspace could not be loaded. Retry to check the current state.')
      }
    } finally {
      if (!controller.signal.aborted) {
        pending.current = false
        setBusy(false)
      }
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    current.current = controller
    pending.current = false
    setData(null)
    void run(controller)
    return () => controller.abort()
  }, [organization, token, endpoint])

  return <>
    <div className="staff-toolbar">
      <button className="button outline" disabled={busy} onClick={() => current.current && void run(current.current)}>
        Refresh workspace
      </button>
      <span role="status">{busy ? 'Updating workspace…' : notice}</span>
    </div>
    {error && <p role="alert" className="staff-error">{error}</p>}
    {data && children(data, busy, action => { if (current.current) void run(current.current, action) })}
  </>
}

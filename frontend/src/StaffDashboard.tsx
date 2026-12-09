import { type ReactNode } from 'react'
import { Navigate, useSearchParams } from 'react-router-dom'
import { request } from './api'
import { LiveStatus } from './live'
import { useWorkspace } from './useWorkspace'
import { displayName, useAuth } from './Auth'
import './staff.css'

export type StaffRole = 'operator' | 'organization_admin'
export type StaffRequest = <T>(path: string, method?: string, body?: object) => Promise<T>

export function StaffDashboard<T>({ role, title, children }: {
  role: StaffRole
  title: string
  children: (data: T, busy: boolean, mutate: (action: (api: StaffRequest) => Promise<unknown>) => void,
    profileId: string, scope: { organization: string; token: string }) => ReactNode
}) {
  const { session, loading, profile, error, retry } = useAuth()
  if (!loading && !session) return <Navigate to="/business/login" replace />
  const organizations = profile?.memberships.filter(org => org.roles.includes(role)) ?? []
  return <main className="shell staff-page" id="main">
    <header className="workspace-heading"><h1>{title}</h1>
      {organizations.length > 0 && <p>{displayName(session) || session?.user.email}</p>}</header>
    {loading && <p role="status">Verifying your access…</p>}
    {error && <div role="alert">{error} <button className="button outline" onClick={retry}>Retry</button></div>}
    {profile && !organizations.length && <Navigate to="/business/login" replace />}
    {profile && session && organizations.length > 0 &&
      <StaffOrganizations<T> key={profile.id + ':' + role} organizations={organizations} token={session.access_token}
        endpoint={role === 'operator' ? '/operator' : '/admin'}>
        {(data, busy, mutate, organization) => children(data, busy, mutate, profile.id, { organization, token: session.access_token })}
      </StaffOrganizations>}
  </main>
}

type Render<T> = (data: T, busy: boolean, mutate: (action: (api: StaffRequest) => Promise<unknown>) => void, organization: string) => ReactNode

function StaffOrganizations<T>({ organizations, token, endpoint, children }: {
  organizations: { id: string; name: string }[]; token: string; endpoint: string; children: Render<T>
}) {
  const [params, setParams] = useSearchParams()
  const selected = params.get('organization')
  const organization = organizations.find(org => org.id === selected) ?? organizations[0]
  return <>
    {organizations.length > 1 ? <label className="staff-field staff-org">Business
      <select value={organization.id} onChange={event => setParams({ organization: event.target.value }, { replace: true })}>
        {organizations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
      </select>
    </label> : <p className="selected-workspace">{organization.name}</p>}
    <StaffWorkspace<T> key={organization.id} organization={organization.id} token={token} endpoint={endpoint}>
      {children}
    </StaffWorkspace>
  </>
}

function StaffWorkspace<T>({ organization, token, endpoint, children }: {
  organization: string; token: string; endpoint: string; children: Render<T>
}) {
  function apiFor(signal: AbortSignal): StaffRequest {
    return (path, method = 'GET', body) => request('/organizations/' + encodeURIComponent(organization) + path, {
      method, signal, cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token, ...(body && { 'Content-Type': 'application/json' }) },
      ...(body && { body: JSON.stringify(body) }),
    })
  }

  const role = endpoint === '/admin' ? 'organization_admin' : 'operator'
  const { data, busy, notice, error, synced, stale, connection, run } = useWorkspace<T>(
    organization, token, role, signal => apiFor(signal)<T>(endpoint),
  )

  return <>
    <div className="staff-toolbar">
      <button className="button outline" disabled={busy} onClick={() => void run()}>
        Refresh workspace
      </button>
      <span role="status">{busy ? 'Updating workspace…' : notice}</span>
    </div>
    <LiveStatus state={connection} synced={synced} stale={stale} />
    {error && <p role="alert" className="staff-error">{error}</p>}
    {data && children(data, busy, action => { void run(async signal => {
      await action(apiFor(signal))
      return 'Changes saved.'
    }) }, organization)}
  </>
}

import { ArrowRight, Search, Building2, Clock3, History, RefreshCw, Ticket, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { ApiError } from './api'
import { LiveStatus } from './live'
import { Notifications, type Inbox } from './Notifications'
import { useWorkspace } from './useWorkspace'
import { displayName, useAuth } from './Auth'
import { customerApi, type CustomerBranch, type CustomerSnapshot, type CustomerToken } from './customerApi'
import { DigitalToken, TokenBadge } from './DigitalToken'
import './customer.css'

type Organization = { id: string; name: string }

function ServicePicker({ branches, tokens, busy, join }: {
  branches: CustomerBranch[]; tokens: CustomerToken[]; busy: boolean; join: (id: string) => void
}) {
  const [branchId, setBranchId] = useState('')
  const [serviceId, setServiceId] = useState('')
  const branch = branches.find(item => item.id === branchId) ?? branches[0]
  const service = branch?.services.find(item => item.id === serviceId) ?? branch?.services[0]
  const existing = service && tokens.some(token => token.service_id === service.id)

  return <section className="customer-panel customer-queues" aria-labelledby="queue-heading">
    <div className="customer-panel-heading"><Building2 size={21} aria-hidden="true" /><h2 id="queue-heading">Find a queue</h2></div>
    {!branch ? <p className="customer-empty">This organization has no active branches yet.</p> : <>
      <label className="customer-select">Branch
        <select value={branch.id} disabled={busy} onChange={event => {
          setBranchId(event.target.value)
          setServiceId('')
        }}>
          {branches.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>
      {branch.location && <p className="customer-location">{branch.location}</p>}
      {!service ? <p className="customer-empty">There are no services at this branch yet.</p> : <>
        <fieldset className="customer-services" disabled={busy}>
          <legend>Select a service</legend>
          {branch.services.map(item => <label key={item.id} className="customer-service">
            <input type="radio" name="customer-service" value={item.id} checked={service.id === item.id}
              onChange={() => setServiceId(item.id)} />
            <span><strong>{item.name}</strong>{item.description && <small>{item.description}</small>}</span>
            <span className="customer-service-state">{item.accepting ? `${item.waiting} waiting` : 'Closed'}</span>
          </label>)}
        </fieldset>
        <div className="customer-queue-detail">
          <h3>{service.name}</h3>
          <dl className="customer-metrics">
            <div><dt><UsersRound size={15} aria-hidden="true" /> Waiting</dt><dd>{service.waiting}</dd></div>
            <div><dt><Clock3 size={15} aria-hidden="true" /> Est. wait if you join</dt>
              <dd>{service.estimated_wait_minutes === null ? 'Unavailable' : `~${service.estimated_wait_minutes} min`}</dd></div>
          </dl>
          {service.estimated_wait_minutes !== null &&
            <p>{service.prediction_method === 'synthetic_demo' ? 'ML-assisted estimate · synthetic demonstration' : 'Standard estimate'}</p>}
          <p>{!service.accepting ? 'This queue is not accepting new tokens.' :
            service.operating_counters === 0 ? 'No counters are operating. You can join, but the wait is unknown.' :
            `${service.available_counters} of ${service.operating_counters} operating counters available. Wait times are approximate.`}</p>
          {existing && <p>You already have an active token for this service.</p>}
          <button className="button primary" type="button" disabled={busy || !service.accepting || existing}
            onClick={() => join(service.id)}>Join queue <ArrowRight size={16} aria-hidden="true" /></button>
        </div>
      </>}
    </>}
  </section>
}

function PreviousTokens({ data }: { data: CustomerSnapshot }) {
  return <section className="customer-panel customer-history" aria-labelledby="history-heading">
    <div className="customer-panel-heading"><History size={21} aria-hidden="true" /><h2 id="history-heading">Token history</h2></div>
    {!data.history.length ? <p className="customer-empty">Completed, cancelled, and no-show tokens will appear here.</p> :
      <ul className="customer-history-list">
        {data.history.map(token => <li key={token.id}>
          <strong>{token.number}</strong>
          <span>{token.service_name}<small>{data.organization_name} · {token.branch_name}</small></span>
          <time dateTime={token.created_at}>{new Date(token.created_at).toLocaleString([], {
            dateStyle: 'medium', timeStyle: 'short',
          })}</time>
          <TokenBadge status={token.status} />
        </li>)}
      </ul>}
    {data.history_truncated && <p className="customer-location">Showing the latest 25 previous tokens.</p>}
  </section>
}

type CustomerView = 'home' | 'queues' | 'history' | 'notifications'

function OrganizationQueues({ organization, accessToken, subject, view }: {
  organization: Organization; accessToken: string; subject: string; view: CustomerView
}) {
  const api = (signal: AbortSignal) => customerApi(organization.id, accessToken, signal)
  const workspace = useWorkspace(organization.id, accessToken, 'customer', async signal => {
    const data = await api(signal).snapshot()
    let inbox: Inbox | null = null
    try { inbox = await api(signal).inbox() }
    catch (failure) {
      if (failure instanceof ApiError && [401, 403, 404].includes(failure.status)) throw failure
      // The queue remains usable when inbox storage is temporarily unavailable.
    }
    return { data, inbox }
  })
  const { busy, notice, error, synced, stale, connection, run } = workspace
  const data = workspace.data?.data

  return <div className="customer-workspace">
    <div className="customer-refresh">
      <button className="button outline" type="button" disabled={busy} onClick={() => void run()}>
        <RefreshCw size={16} aria-hidden="true" /> Refresh queues and tokens
      </button>
      <p role="status">{busy ? 'Updating your queues and tokens…' : notice}</p>
    </div>
    <LiveStatus state={connection} synced={synced} stale={stale} />
    {data && <Notifications expanded={view === 'notifications'} inbox={workspace.data?.inbox ?? null} subject={subject} busy={busy}
      calledTokens={data.active_tokens.filter(item => item.status === 'called').map(item => item.id)}
      error={!workspace.data?.inbox} mark={id => { void run(signal => api(signal).mark(id)) }} />}
    {error && <p role="alert" className="customer-error">{error} {data && 'Showing the last loaded snapshot.'}</p>}
    {data && (view === 'home' || view === 'queues') && <div className="customer-grid" aria-busy={busy}>
      <ServicePicker branches={data.branches} tokens={data.active_tokens} busy={busy}
        join={id => { void run(async signal => `Token ${(await api(signal).join(id)).number} issued.`) }} />
      <section className="customer-panel customer-active" aria-labelledby="active-heading">
        <div className="customer-panel-heading"><Ticket size={21} aria-hidden="true" /><h2 id="active-heading">Active tokens</h2></div>
        {data.active_tokens.length ? <div className="customer-token-list">
          {data.active_tokens.map(token => <div key={token.id} className="customer-token">
            <DigitalToken token={token} organization={data.organization_name} service={token.service_name}
              location={[token.branch_name, token.branch_location].filter(Boolean).join(' · ')}
              counter={token.counter_name ?? undefined} label={`Token ${token.number}`} />
            {token.initial_wait_minutes != null && <p className="customer-location">
              At join: ~{token.initial_wait_minutes} min · {token.initial_prediction_method === 'synthetic_demo' ? 'synthetic ML demonstration' : 'standard estimate'}
            </p>}
            {(token.status === 'waiting' || token.status === 'called') &&
              <button className="button outline" type="button" disabled={busy}
                onClick={() => {
                  if (window.confirm(`Cancel token ${token.number}?`)) {
                    void run(async signal => `Token ${(await api(signal).cancel(token.id)).number} cancelled.`)
                  }
                }}>Cancel token <span className="sr-only">{token.number}</span></button>}
          </div>)}
        </div> : <div className="customer-empty"><Ticket size={25} aria-hidden="true" />
          <p>You have no active tokens here. Join a service queue to get your digital token.</p></div>}
      </section>
    </div>}
    {data && view === 'history' && <PreviousTokens data={data} />}
  </div>
}

function CustomerSpaces({ organizations, accessToken, subject, view }: { organizations: Organization[]; accessToken: string; subject: string; view: CustomerView }) {
  const [params] = useSearchParams()
  const [selected, setSelected] = useState(params.get('organization') ?? '')
  const organization = organizations.find(item => item.id === selected) ?? organizations[0]
  return <>
    {organizations.length > 1 ? <label className="customer-select customer-org">Business
      <select value={organization.id} onChange={event => setSelected(event.target.value)}>
        {organizations.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </label> : <p className="selected-workspace">{organization.name}</p>}
    <OrganizationQueues key={organization.id} organization={organization} accessToken={accessToken} subject={subject} view={view} />
  </>
}

const viewTitles = { queues: 'My queues', history: 'Queue history', notifications: 'Notifications' }

export function CustomerDashboard({ view = 'home' }: { view?: CustomerView }) {
  const { session, profile, loading, error, retry } = useAuth()
  if (!loading && !session) return <Navigate to="/customer/login" replace />
  const organizations = profile?.memberships.filter(item => item.roles.includes('customer')) ?? []
  const name = displayName(session).split(/\s+/)[0]
  return <main id="main" className="shell customer-page">
    <header className={'workspace-heading ' + (view === 'home' ? 'customer-home-heading' : '')}>
      <h1>{view === 'home' ? (name ? `Welcome, ${name}.` : 'Welcome to QueueLess.') : viewTitles[view]}</h1>
      {view === 'home' && <>
        <p>Find a business and get in line before you arrive.</p>
        <form method="get" action="/customer/discover" className="customer-search">
          <label className="sr-only" htmlFor="customer-search">Search for a business, service or location</label>
          <input type="search" id="customer-search" name="q" placeholder="Search for a business, service or location" maxLength={100} />
          <button className="button primary"><Search size={18} /> Search</button>
        </form>
      </>}
    </header>
    {loading && <p role="status">Loading your account…</p>}
    {error && <div className="customer-panel"><p role="alert" className="customer-error">{error}</p>
      <button className="button outline" onClick={retry}>Retry</button></div>}
    {!loading && profile && !organizations.length && <section className="customer-panel customer-no-access">
      <h2>{view === 'history' ? 'No previous tokens' : view === 'notifications' ? 'No queue notifications' : 'No queues yet'}</h2>
      <p>Your queue activity will appear here after you join a service.</p>
      {view !== 'home' && <Link className="text-link" to="/customer/discover">Find a business <ArrowRight size={16} /></Link>}
    </section>}
    {profile && session && organizations.length > 0 &&
      <CustomerSpaces key={profile.id} organizations={organizations} accessToken={session.access_token} subject={profile.id} view={view} />}
  </main>
}

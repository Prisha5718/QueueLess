import { ArrowLeft, ArrowRight, Building2, Clock3, History, RefreshCw, Ticket, UsersRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { ApiError } from './api'
import { useAuth } from './Auth'
import { customerApi, type CustomerBranch, type CustomerSnapshot, type CustomerToken } from './customerApi'
import { DigitalToken, TokenBadge } from './DigitalToken'
import './customer.css'

type Organization = { id: string; name: string }

function failureMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'Something went wrong. Try refreshing.'
  if (error.status === 401) return 'Your session could not be verified. Return to your account and sign in again.'
  if (error.status === 403 || error.status === 404) return 'This organization or queue is no longer available to you.'
  return error.message
}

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

function OrganizationQueues({ organization, accessToken }: { organization: Organization; accessToken: string }) {
  const [data, setData] = useState<CustomerSnapshot | null>(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const inFlight = useRef(false)
  const activeRequest = useRef<symbol | null>(null)
  const api = customerApi(organization.id, accessToken)

  useEffect(() => {
    const version = Symbol()
    activeRequest.current = version
    inFlight.current = true
    setBusy(true)
    setData(null)
    setError('')
    setNotice('')
    void customerApi(organization.id, accessToken).snapshot().then(
      result => { if (activeRequest.current === version) setData(result) },
      failure => { if (activeRequest.current === version) setError(failureMessage(failure)) },
    ).finally(() => {
      if (activeRequest.current === version) {
        inFlight.current = false
        setBusy(false)
      }
    })
    return () => { activeRequest.current = null }
  }, [organization.id, accessToken])

  async function run(action?: () => Promise<string>) {
    const version = activeRequest.current
    if (!version || inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setError('')
    setNotice('')
    try {
      let conflict = ''
      try {
        const message = await action?.()
        if (activeRequest.current !== version) return
        if (message) setNotice(message)
      } catch (failure) {
        if (!(failure instanceof ApiError) || failure.status !== 409) throw failure
        if (activeRequest.current !== version) return
        conflict = failureMessage(failure)
        setData(null)
      }
      const result = await api.snapshot()
      if (activeRequest.current === version) {
        setData(result)
        setNotice(previous => conflict || previous)
      }
    } catch (failure) {
      if (activeRequest.current !== version) return
      if (failure instanceof ApiError && (failure.status === 401 || failure.status === 403 || failure.status === 404)) {
        setData(null)
        setNotice('')
      }
      setError(failureMessage(failure))
    } finally {
      if (activeRequest.current === version) {
        inFlight.current = false
        setBusy(false)
      }
    }
  }

  return <div className="customer-workspace">
    <div className="customer-refresh">
      <button className="button outline" type="button" disabled={busy} onClick={() => void run()}>
        <RefreshCw size={16} aria-hidden="true" /> Refresh queues and tokens
      </button>
      <p role="status">{busy ? 'Updating your queues and tokens…' : notice}</p>
    </div>
    {error && <p role="alert" className="customer-error">{error} {data && 'Showing the last loaded snapshot.'}</p>}
    {data && <div className="customer-grid" aria-busy={busy}>
      <ServicePicker branches={data.branches} tokens={data.active_tokens} busy={busy}
        join={id => { void run(async () => `Token ${(await api.join(id)).number} issued.`) }} />
      <section className="customer-panel customer-active" aria-labelledby="active-heading">
        <div className="customer-panel-heading"><Ticket size={21} aria-hidden="true" /><h2 id="active-heading">Active tokens</h2></div>
        {data.active_tokens.length ? <div className="customer-token-list">
          {data.active_tokens.map(token => <div key={token.id} className="customer-token">
            <DigitalToken token={token} organization={data.organization_name} service={token.service_name}
              location={[token.branch_name, token.branch_location].filter(Boolean).join(' · ')}
              counter={token.counter_name ?? undefined} label={`Token ${token.number}`} />
            {(token.status === 'waiting' || token.status === 'called') &&
              <button className="button outline" type="button" disabled={busy}
                onClick={() => {
                  if (window.confirm(`Cancel token ${token.number}?`)) {
                    void run(async () => `Token ${(await api.cancel(token.id)).number} cancelled.`)
                  }
                }}>Cancel token <span className="sr-only">{token.number}</span></button>}
          </div>)}
        </div> : <div className="customer-empty"><Ticket size={25} aria-hidden="true" />
          <p>You have no active tokens here. Join a service queue to get your digital token.</p></div>}
      </section>
      <PreviousTokens data={data} />
    </div>}
  </div>
}

function CustomerSpaces({ organizations, accessToken }: { organizations: Organization[]; accessToken: string }) {
  const [selected, setSelected] = useState('')
  const organization = organizations.find(item => item.id === selected) ?? organizations[0]
  return <>
    <label className="customer-select customer-org">Organization
      <select value={organization.id} onChange={event => setSelected(event.target.value)}>
        {organizations.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </label>
    <OrganizationQueues key={organization.id} organization={organization} accessToken={accessToken} />
  </>
}

export function CustomerDashboard() {
  const { session, profile, loading, error, retry } = useAuth()
  if (!loading && !session) return <Navigate to="/login" replace />
  const organizations = profile?.memberships.filter(item => item.roles.includes('customer')) ?? []
  return <main id="main" className="shell customer-page">
    <Link to="/account" className="text-link"><ArrowLeft size={17} aria-hidden="true" /> Back to account</Link>
    <header className="customer-hero">
      <p className="eyebrow"><span /> Customer dashboard</p>
      <h1>Welcome back.</h1>
      {session?.user.email && <p className="customer-identity">{session.user.email}</p>}
      <p>Find a service, join its queue, and track your turn.</p>
    </header>
    {loading && <p role="status">Loading your customer access…</p>}
    {error && <div className="customer-panel"><p role="alert" className="customer-error">{error}</p>
      <button className="button outline" onClick={retry}>Retry</button></div>}
    {!loading && profile && !organizations.length && <section className="customer-panel customer-no-access">
      <h2>Customer access required</h2>
      <p>You don’t have a customer membership. Ask an organization administrator to grant customer access.</p>
    </section>}
    {profile && session && organizations.length > 0 &&
      <CustomerSpaces key={profile.id} organizations={organizations} accessToken={session.access_token} />}
  </main>
}

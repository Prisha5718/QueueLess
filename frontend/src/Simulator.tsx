import { useEffect, useState, type ReactNode } from 'react'
import { Activity, ArrowLeft, Building2, Check, RefreshCw, UserRound, UsersRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError } from './api'
import { DigitalToken, TokenBadge, tokenLabels } from './DigitalToken'
import {
  simulatorApi, type AvailabilityAction, type Counter, type Dashboard,
  type Service, type ServiceAction, type SimulatorToken, type TokenStatus,
} from './simulatorApi'
import './simulator.css'

const counterStates = {
  available: 'Available', reserved: 'Reserved', busy: 'Busy', paused: 'Paused', closed: 'Closed',
}

const eventNames: Record<string, string> = {
  ...tokenLabels, joined: 'Joined queue', counter_pause: 'Counter paused',
  counter_resume: 'Counter resumed', counter_close: 'Counter closed', counter_reopen: 'Counter reopened',
}

const active = (token: SimulatorToken | undefined) =>
  token?.status === 'waiting' || token?.status === 'called' || token?.status === 'in_service'

function Panel({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) {
  return <section className="sim-panel">
    <h2 className="sim-panel-heading"><span className="tile-icon">{icon}</span>{title}</h2>
    {children}
  </section>
}

function Customer({ data, service, token, pending, select, join, cancel, refresh }: {
  data: Dashboard; service: Service | undefined; token: SimulatorToken | undefined; pending: boolean
  select: (id: string) => void; join: () => void; cancel: () => void; refresh: () => void
}) {
  return <Panel title="Customer queue" icon={<UserRound size={21} />}>
    <fieldset disabled={pending} className="sim-service-field">
      <legend>Choose a service</legend>
      <div className="sim-services">
        {data.services.map(item => <label key={item.id} className="sim-service">
          <input type="radio" name="customer-service" checked={service?.id === item.id}
            aria-labelledby={`service-${item.id}`} aria-describedby={`service-details-${item.id}`}
            onChange={() => select(item.id)} />
          <span className="sim-service-content"><strong id={`service-${item.id}`}>{item.name}</strong>
            <span id={`service-details-${item.id}`}><small>{item.description}</small>
              <small className="sim-service-metrics"><b>{item.waiting}</b> waiting · {item.available_counters} available / {item.operating_counters} operating</small>
            </span>
          </span>
          {service?.id === item.id && <Check size={17} className="sim-selection" aria-hidden="true" />}
        </label>)}
      </div>
    </fieldset>
    {token && service ? <DigitalToken token={token} organization={data.organization.name} service={service.name}
      location={`${data.branch.name} · ${data.branch.location}`} label="Customer token"
      counter={token.status === 'called' || token.status === 'in_service'
        ? data.counters.find(item => item.id === token.counter_id)?.name : undefined} /> :
      <p className="sim-empty">Join the selected queue to receive a digital token.</p>}
    <div className="actions">
      <button className="button primary" disabled={pending || !service?.accepting || active(token)} onClick={join}>Join queue</button>
      <button className="button outline" disabled={pending || (token?.status !== 'waiting' && token?.status !== 'called')}
        onClick={cancel}>Cancel token</button>
      <button className="button outline" disabled={pending} onClick={refresh}><RefreshCw size={16} aria-hidden="true" /> Refresh queue</button>
    </div>
  </Panel>
}

function Operator({ data, counter, service, pending, selectCounter, selectService, call, serve, availability }: {
  data: Dashboard; counter: Counter | undefined; service: Service | undefined; pending: boolean
  selectCounter: (id: string) => void; selectService: (id: string) => void; call: () => void
  serve: (action: ServiceAction) => void; availability: (action: AvailabilityAction) => void
}) {
  const assigned = counter?.token
  const assignedService = data.services.find(item => item.id === assigned?.service_id)
  const canCall = counter?.status === 'available' && Boolean(service?.waiting)
  const canStart = counter?.status === 'reserved'
  const canComplete = counter?.status === 'busy'
  return <Panel title="Operator simulator" icon={<Building2 size={21} />}>
    <div className="sim-selects">
      <label>Service counter
        <select value={counter?.id ?? ''} disabled={pending} onChange={event => selectCounter(event.target.value)}>
          {data.counters.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>
      <label>Call from service
        <select value={service?.id ?? ''} disabled={pending} onChange={event => selectService(event.target.value)}>
          {data.services.filter(item => counter?.service_ids.includes(item.id)).map(item =>
            <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>
    </div>
    <dl className="sim-counter-summary">
      <div><dt>Counter status</dt><dd className="sim-status">{counter ? counterStates[counter.status] : 'Unknown'}</dd></div>
      <div><dt>Selected queue</dt><dd>{service?.waiting ?? 0} waiting</dd></div>
    </dl>
    <div className="sim-assignment">
      <div><small>Assigned token</small><strong>{assigned?.number ?? 'None'}</strong>
        {assignedService && <small>{assignedService.name}</small>}
      </div>
      {assigned && <TokenBadge status={assigned.status} />}
    </div>
    {service?.waiting === 0 && <p className="sim-empty">The selected queue is empty.</p>}
    <h3 className="sim-action-heading">Service actions</h3>
    <div className="actions">
      <button className={`button ${canCall ? 'primary' : 'outline'}`} disabled={pending || !canCall} onClick={call}>Call next</button>
      <button className={`button ${canStart ? 'primary' : 'outline'}`} disabled={pending || !canStart} onClick={() => serve('start')}>Start service</button>
      <button className={`button ${canComplete ? 'primary' : 'outline'}`} disabled={pending || !canComplete} onClick={() => serve('complete')}>Complete service</button>
      <button className="button outline" disabled={pending || !canStart} onClick={() => serve('no-show')}>Mark no show</button>
    </div>
    <div className="sim-availability">
      <h3 className="sim-action-heading">Counter management</h3>
      <div className="actions">
        <button className="button outline small" disabled={pending || counter?.status !== 'available'} onClick={() => availability('pause')}>Pause</button>
      <button className="button outline small" disabled={pending || counter?.status !== 'paused'} onClick={() => availability('resume')}>Resume</button>
      <button className="button outline small" disabled={pending || (counter?.status !== 'available' && counter?.status !== 'paused')}
        onClick={() => availability('close')}>Close</button>
      <button className="button outline small" disabled={pending || counter?.status !== 'closed'} onClick={() => availability('reopen')}>Reopen</button>
      </div>
    </div>
  </Panel>
}

function Monitoring({ data }: { data: Dashboard }) {
  const statistics = data.statistics
  const longest = Math.max(1, ...data.services.map(service => service.waiting))
  return <Panel title="Queue monitoring" icon={<Activity size={21} />}>
    <dl className="sim-stats">
      {Object.entries(tokenLabels).map(([key, label]) => <div key={key}>
        <dt>{label}</dt><dd>{statistics.tokens[key as TokenStatus]}</dd>
      </div>)}
      <div><dt>Available counters</dt><dd>{statistics.available_counters}</dd></div>
    </dl>
    <div className="sim-monitor-details">
      <div><h3>Queue length by service</h3>
        <ul className="sim-lengths">{data.services.map(service => <li key={service.id}>
          <span>{service.name}</span><strong>{service.waiting} waiting</strong>
          <span className="sim-queue-track" aria-hidden="true"><span style={{ width: `${100 * service.waiting / longest}%` }} /></span>
        </li>)}</ul>
      </div>
      <div><h3>Recent activity</h3>
        {data.events.length === 0 ? <p className="sim-empty">Activity appears when someone uses the simulator.</p> :
          <ol className="sim-events">{data.events.slice(0, 8).map(event => {
            const context = [
              data.services.find(service => service.id === event.service_id)?.name,
              data.counters.find(counter => counter.id === event.counter_id)?.name,
            ].filter(Boolean).join(' · ')
            return <li key={event.id}>
              <span><strong>{eventNames[event.kind] || event.kind}</strong>
                {event.token_number && <span className="sim-event-token"> {event.token_number}</span>}
                {context && <small>{context}</small>}
              </span>
              <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleString([], {
                month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
              })}</time>
            </li>
          })}</ol>}
      </div>
    </div>
  </Panel>
}

export function Simulator() {
  const [data, setData] = useState<Dashboard | null>(null)
  const [tokens, setTokens] = useState<Record<string, SimulatorToken>>({})
  const [customerId, setCustomerId] = useState('')
  const [counterId, setCounterId] = useState('')
  const [operatorId, setOperatorId] = useState('')
  const [pending, setPending] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const service = data?.services.find(item => item.id === customerId) ?? data?.services[0]
  const counter = data?.counters.find(item => item.id === counterId) ?? data?.counters[0]
  const eligible = data?.services.filter(item => counter?.service_ids.includes(item.id))
  const operatorService = eligible?.find(item => item.id === operatorId) ?? eligible?.[0]
  const token = service ? tokens[service.id] : undefined
  const assigned = counter?.token

  function remember(next: SimulatorToken) {
    sessionStorage.setItem('qls-simulator-token-' + next.service_id, next.id)
    setTokens(current => ({ ...current, [next.service_id]: next }))
  }

  async function refresh() {
    const next = await simulatorApi.dashboard()
    setData(next)
    const entries = await Promise.all(next.services.map(async item => {
      const key = 'qls-simulator-token-' + item.id
      const id = sessionStorage.getItem(key)
      if (!id) return []
      try {
        return [[item.id, await simulatorApi.token(id)]] as const
      } catch (failure) {
        if (!(failure instanceof ApiError) || failure.status !== 404) throw failure
        sessionStorage.removeItem(key)
        return []
      }
    }))
    setTokens(Object.fromEntries(entries.flat()))
  }

  async function run(action?: () => Promise<string>) {
    setPending(true)
    setError('')
    setNotice('')
    try {
      const message = action ? await action() : ''
      setNotice(message)
      await refresh()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The simulator could not load.')
      if (failure instanceof ApiError && failure.status === 409) {
        try { await refresh() } catch { /* Keep the original action error visible. */ }
      }
    } finally {
      setPending(false)
    }
  }

  useEffect(() => { void run() }, [])

  async function join(serviceId: string) {
    const key = 'qls-simulator-participant'
    const participant = sessionStorage.getItem(key) || crypto.randomUUID()
    sessionStorage.setItem(key, participant)
    const issued = await simulatorApi.join(serviceId, participant)
    remember(issued)
    return `Joined the queue with token ${issued.number}.`
  }

  return <main id="main" className="shell simulator">
    <Link className="text-link" to="/"><ArrowLeft size={17} /> Back to home</Link>
    <header className="sim-hero">
      <div><p className="eyebrow"><span /> Fictional college demo</p><h1>Queue simulator</h1>
        <p>{data ? `${data.organization.name} · ${data.branch.name} · ${data.branch.location}` :
          'Explore a college administration queue.'}</p>
      </div>
      <button className="button outline" disabled={pending} onClick={() => void run()}>
        <RefreshCw size={17} /> Refresh simulator
      </button>
    </header>
    <div className="sim-notice"><UsersRound size={19} /><p>Use the customer and operator views together. Wait times are approximate. {data?.storage === 'postgres'
      ? 'This demo stores queue state in PostgreSQL.' : 'In-memory demo state resets when the backend restarts.'}</p></div>
    <p className="sim-feedback" role="status">{pending ? 'Updating simulator…' : notice}</p>
    {error && <p className="sim-feedback error" role="alert">{error}</p>}
    {data && <>
      <div className="sim-grid">
        <Customer data={data} service={service} token={token} pending={pending} select={setCustomerId}
          join={() => service && void run(() => join(service.id))}
          refresh={() => void run(async () => 'Queue refreshed.')}
          cancel={() => token && window.confirm(`Cancel token ${token.number}?`) && void run(async () => {
            remember(await simulatorApi.cancel(token.id))
            return `Token ${token.number} cancelled.`
          })} />
        <Operator data={data} counter={counter} service={operatorService} pending={pending}
          selectCounter={setCounterId} selectService={setOperatorId}
          call={() => counter && operatorService && void run(async () => {
            const called = await simulatorApi.call(counter.id, operatorService.id)
            return called ? `Called token ${called.number}.` : 'The selected queue is empty.'
          })}
          serve={action => {
            if (!counter || !assigned || (action === 'no-show' && !window.confirm(`Mark ${assigned.number} as a no-show?`))) return
            void run(async () => {
              const updated = await simulatorApi.serve(counter.id, assigned.id, action)
              return `Token ${updated.number} · ${tokenLabels[updated.status]}.`
            })
          }}
          availability={action => {
            if (!counter || (action === 'close' && !window.confirm(`Close ${counter.name}?`))) return
            void run(async () => {
              const updated = await simulatorApi.availability(counter.id, action)
              return `${updated.name} · ${counterStates[updated.status]}.`
            })
          }} />
      </div>
      <Monitoring data={data} />
    </>}
  </main>
}

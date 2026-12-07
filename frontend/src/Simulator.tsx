import { useEffect, useState, type ReactNode } from 'react'
import { Activity, ArrowLeft, Building2, Clock3, RefreshCw, Ticket, UserRound, UsersRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError } from './api'
import {
  simulatorApi, type AvailabilityAction, type Counter, type Dashboard,
  type Service, type ServiceAction, type SimulatorToken, type TokenStatus,
} from './simulatorApi'
import './simulator.css'

const states: Record<TokenStatus, string> = {
  waiting: 'Waiting', called: 'Called', in_service: 'In service',
  completed: 'Completed', cancelled: 'Cancelled', no_show: 'No show',
}

const counterStates = {
  available: 'Available', reserved: 'Reserved', busy: 'Busy', paused: 'Paused', closed: 'Closed',
}

const tokenMessages: Record<TokenStatus, string> = {
  waiting: 'Your place is held in the queue.',
  called: 'It’s your turn. Please go to the assigned counter.',
  in_service: 'The counter is currently serving your token.',
  completed: 'Your service is complete.',
  cancelled: 'This token has been cancelled.',
  no_show: 'Your turn was missed. You can join again.',
}

const eventNames: Record<string, string> = {
  ...states, joined: 'Joined queue', counter_pause: 'Counter paused',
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

function TokenDetails({ token, counters }: { token: SimulatorToken; counters: Counter[] }) {
  const counter = counters.find(item => item.token?.id === token.id)
  return <div className="sim-ticket" aria-label="Customer token">
    <div className="sim-ticket-header">
      <span><Ticket size={17} /> Digital token</span><span className="sim-status">{states[token.status]}</span>
    </div>
    <strong className="sim-number">{token.number}</strong>
    <p role="status">{tokenMessages[token.status]} {counter?.name}</p>
    {token.status === 'waiting' && <dl className="token-metrics">
      <div><dt>Queue position</dt><dd>#{token.position}</dd></div>
      <div><dt><Clock3 size={15} /> Estimated wait</dt>
        <dd>{token.estimated_wait_minutes === null ? 'Unknown' : `~${token.estimated_wait_minutes} min`}</dd>
      </div>
    </dl>}
  </div>
}

function Customer({ data, service, token, pending, select, join, cancel }: {
  data: Dashboard; service: Service | undefined; token: SimulatorToken | undefined; pending: boolean
  select: (id: string) => void; join: () => void; cancel: () => void
}) {
  return <Panel title="Customer queue" icon={<UserRound size={21} />}>
    <fieldset disabled={pending} className="sim-service-field">
      <legend>Choose a service</legend>
      <div className="sim-services">
        {data.services.map(item => <label key={item.id} className="sim-service">
          <input type="radio" name="customer-service" checked={service?.id === item.id} onChange={() => select(item.id)} />
          <span><strong>{item.name}</strong><small>{item.description}</small>
            <small>{item.waiting} waiting · {item.available_counters} available / {item.operating_counters} operating</small>
          </span>
        </label>)}
      </div>
    </fieldset>
    {token ? <TokenDetails token={token} counters={data.counters} /> :
      <p className="sim-empty">Join the selected queue to receive a digital token.</p>}
    <div className="actions">
      <button className="button primary" disabled={pending || !service?.accepting || active(token)} onClick={join}>Join queue</button>
      <button className="button outline" disabled={pending || (token?.status !== 'waiting' && token?.status !== 'called')}
        onClick={cancel}>Cancel token</button>
    </div>
  </Panel>
}

function Operator({ data, counter, service, pending, selectCounter, selectService, call, serve, availability }: {
  data: Dashboard; counter: Counter | undefined; service: Service | undefined; pending: boolean
  selectCounter: (id: string) => void; selectService: (id: string) => void; call: () => void
  serve: (action: ServiceAction) => void; availability: (action: AvailabilityAction) => void
}) {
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
      <div><dt>Assigned token</dt><dd>{counter?.token ? `${counter.token.number} · ${states[counter.token.status]}` : 'None'}</dd></div>
    </dl>
    {service?.waiting === 0 && <p className="sim-empty">The selected queue is empty.</p>}
    <div className="actions">
      <button className="button primary" disabled={pending || counter?.status !== 'available' || !service?.waiting} onClick={call}>Call next</button>
      <button className="button outline" disabled={pending || counter?.status !== 'reserved'} onClick={() => serve('start')}>Start service</button>
      <button className="button outline" disabled={pending || counter?.status !== 'busy'} onClick={() => serve('complete')}>Complete service</button>
      <button className="button outline" disabled={pending || counter?.status !== 'reserved'} onClick={() => serve('no-show')}>Mark no show</button>
    </div>
    <div className="actions sim-availability">
      <button className="button outline small" disabled={pending || counter?.status !== 'available'} onClick={() => availability('pause')}>Pause</button>
      <button className="button outline small" disabled={pending || counter?.status !== 'paused'} onClick={() => availability('resume')}>Resume</button>
      <button className="button outline small" disabled={pending || (counter?.status !== 'available' && counter?.status !== 'paused')}
        onClick={() => availability('close')}>Close</button>
      <button className="button outline small" disabled={pending || counter?.status !== 'closed'} onClick={() => availability('reopen')}>Reopen</button>
    </div>
  </Panel>
}

function Monitoring({ data }: { data: Dashboard }) {
  const statistics = data.statistics
  return <Panel title="Queue monitoring" icon={<Activity size={21} />}>
    <dl className="sim-stats">
      {Object.entries(states).map(([key, label]) => <div key={key}>
        <dt>{label}</dt><dd>{statistics.tokens[key as TokenStatus]}</dd>
      </div>)}
      <div><dt>Available counters</dt><dd>{statistics.available_counters}</dd></div>
    </dl>
    <div className="sim-monitor-details">
      <div><h3>Queue length by service</h3>
        <ul>{data.services.map(service => <li key={service.id}><span>{service.name}</span><strong>{service.waiting}</strong></li>)}</ul>
      </div>
      <div><h3>Recent activity</h3>
        {data.events.length === 0 ? <p className="sim-empty">Activity appears when someone uses the simulator.</p> :
          <ol>{data.events.slice(0, 8).map(event => <li key={event.id}>
            <span>{[eventNames[event.kind] || event.kind, event.token_number,
              data.counters.find(counter => counter.id === event.counter_id)?.name].filter(Boolean).join(' · ')}</span>
            <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</time>
          </li>)}</ol>}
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

  async function run(action?: () => Promise<unknown>) {
    setPending(true)
    setError('')
    setNotice('')
    try {
      if (action) await action()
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
    remember(await simulatorApi.join(serviceId, participant))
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
    <div className="sim-notice"><UsersRound size={19} /><p>Use the customer and operator views together. Wait times are approximate. The demo resets when the backend restarts.</p></div>
    {pending && <p className="sim-feedback" role="status">Updating simulator…</p>}
    {error && <p className="sim-feedback error" role="alert">{error}</p>}
    {notice && <p className="sim-feedback" role="status">{notice}</p>}
    {data && <>
      <div className="sim-grid">
        <Customer data={data} service={service} token={token} pending={pending} select={setCustomerId}
          join={() => service && void run(() => join(service.id))}
          cancel={() => token && void run(async () => remember(await simulatorApi.cancel(token.id)))} />
        <Operator data={data} counter={counter} service={operatorService} pending={pending}
          selectCounter={setCounterId} selectService={setOperatorId}
          call={() => counter && operatorService && void run(async () => {
            const called = await simulatorApi.call(counter.id, operatorService.id)
            if (!called) setNotice('The selected queue is empty.')
          })}
          serve={action => counter && assigned && void run(() => simulatorApi.serve(counter.id, assigned.id, action))}
          availability={action => counter && void run(() => simulatorApi.availability(counter.id, action))} />
      </div>
      <Monitoring data={data} />
    </>}
  </main>
}

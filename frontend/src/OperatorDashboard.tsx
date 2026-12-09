import { useState } from 'react'
import { Clock3, Headset, Ticket } from 'lucide-react'
import { TokenBadge } from './DigitalToken'
import { StaffDashboard, type StaffRequest } from './StaffDashboard'
import type { TokenStatus } from './simulatorApi'

type Token = { id: string; number: string; service_id: string; status: TokenStatus }
type CounterStatus = 'available' | 'paused' | 'closed' | 'reserved' | 'busy'
type Queue = { id: string; name: string; waiting: number; accepting: boolean; can_call: boolean
  upcoming: (Token & { created_at: string })[] }
type Counter = {
  id: string; name: string; branch_id: string; branch_name: string; status: CounterStatus
  queues: Queue[]; token: Token | null; handled: Record<'completed' | 'no_show', number>
}
type Workspace = { counters: Counter[] }
type Mutate = (action: (api: StaffRequest) => Promise<unknown>) => void

const availability: Record<CounterStatus, string[]> = {
  available: ['pause', 'close'], paused: ['resume', 'close'], closed: ['reopen'], reserved: [], busy: [],
}

function CounterDesk({ counters, busy, mutate }: Workspace & { busy: boolean; mutate: Mutate }) {
  const [branchId, setBranch] = useState('')
  const [counterId, setCounter] = useState('')
  const branches = Array.from(new Map(counters.map(c => [c.branch_id, c.branch_name])))
  const branch = branches.find(([id]) => id === branchId) ?? branches[0]
  const choices = counters.filter(c => c.branch_id === branch[0])
  const counter = choices.find(c => c.id === counterId) ?? choices[0]
  const waiting = new Map(choices.flatMap(c => c.queues.map(queue => [queue.id, queue.waiting] as const)))
  return <>
    <section className="staff-card staff-overview">
      <h2>{branch[1]} overview</h2>
      <dl className="staff-metrics">
        <div><dt>Waiting in assigned queues</dt><dd>{Array.from(waiting.values()).reduce((sum, count) => sum + count, 0)}</dd></div>
        <div><dt>Available assigned counters</dt><dd>{choices.filter(c => c.status === 'available').length}</dd></div>
        <div><dt>In service at assigned counters</dt><dd>{choices.filter(c => c.status === 'busy').length}</dd></div>
        <div><dt>Completed at assigned counters</dt><dd>{choices.reduce((sum, c) => sum + c.handled.completed, 0)}</dd></div>
      </dl>
    </section>
    <div className="staff-selectors">
      <label className="staff-field">Assigned branch<select value={branch[0]} onChange={event => {
        setBranch(event.target.value)
        setCounter('')
      }}>{branches.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label className="staff-field">Assigned counter<select value={counter.id} onChange={event => setCounter(event.target.value)}>
        {choices.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select></label>
    </div>
    <Desk key={counter.id} counter={counter} busy={busy} mutate={mutate} />
  </>
}

function Desk({ counter, busy, mutate }: { counter: Counter; busy: boolean; mutate: Mutate }) {
  const [serviceId, selectService] = useState('')
  const queue = counter.queues.find(s => s.id === serviceId) ?? counter.queues[0]
  const path = '/counters/' + counter.id
  const token = counter.token
  function serve(action: string) {
    if (!token) return
    if (action === 'no-show' && !window.confirm(`Mark ${token.number} as a no-show?`)) return
    mutate(api => api(path + '/service/' + action, 'POST', { token_id: token.id }))
  }

  return <div className="staff-grid">
    <section className="staff-card staff-current" aria-labelledby="current-title">
      <div className="staff-heading"><Headset size={21} aria-hidden="true" /><h2 id="current-title">{counter.name}</h2>
        <span className="staff-chip">{counter.status}</span></div>
      <p>{counter.branch_name}</p>
      <h3>Current token</h3>
      {token ? <div className="staff-token">
        <span>{counter.queues.find(service => service.id === token.service_id)?.name}</span>
        <strong>{token.number}</strong><TokenBadge status={token.status} />
        <div className="staff-actions">
          {token.status === 'called' && <>
            <button className="button primary" disabled={busy} onClick={() => serve('start')}>Start service</button>
            <button className="button outline" disabled={busy} onClick={() => serve('no-show')}>Mark no-show</button>
          </>}
          {token.status === 'in_service' &&
            <button className="button primary" disabled={busy} onClick={() => serve('complete')}>Complete service</button>}
        </div>
      </div> : <p className="staff-empty">No token is assigned to this counter.</p>}
      <div className="staff-actions">
        {availability[counter.status].map(action => <button key={action} className="button outline" disabled={busy}
          onClick={() => {
            if (action !== 'close' || window.confirm(`Close ${counter.name}?`)) {
              mutate(api => api(path + '/availability/' + action, 'POST'))
            }
          }}>{action[0].toUpperCase() + action.slice(1)} counter</button>)}
      </div>
    </section>
    <section className="staff-card">
      <div className="staff-heading"><Ticket size={21} aria-hidden="true" /><h2>Service queue</h2></div>
      {queue ? <>
        <label className="staff-field">Eligible service<select value={queue.id} onChange={event => selectService(event.target.value)}>
          {counter.queues.map(service => <option key={service.id} value={service.id}>{service.name} · {service.waiting} waiting</option>)}
        </select></label>
        <p>{queue.waiting} waiting · {queue.accepting ? 'Accepting new tokens' : 'Closed to new tokens'}</p>
        {queue.upcoming.length > 0 ? <ol className="staff-upcoming" aria-label="Next five tickets">
          {queue.upcoming.map((item, index) => <li key={item.id}>
            <span className="queue-index" aria-label={`Queue position ${index + 1}`}>{index + 1}</span>
            <span><strong>{item.number}</strong><small>{queue.name}</small></span>
            <time dateTime={item.created_at}>Joined {new Date(item.created_at).toLocaleTimeString([], {
              hour: '2-digit', minute: '2-digit',
            })}</time><TokenBadge status="waiting" />
          </li>)}
        </ol> : <p className="staff-empty">No customers are waiting for this service.</p>}
        <button className="button primary" disabled={busy || !queue.can_call} onClick={() => mutate(api =>
          api(path + '/call-next', 'POST', { service_id: queue.id, expected_token_id: queue.upcoming[0].id }))}>
          Call next
        </button>
        {!queue.can_call && queue.waiting > 0 && <p>Make this counter available before calling the next token.</p>}
      </> : <p className="staff-empty">No active services are configured for this counter.</p>}
    </section>
    <section className="staff-card">
      <div className="staff-heading"><Clock3 size={21} aria-hidden="true" /><h2>Counter totals</h2></div>
      <dl className="staff-metrics"><div><dt>Completed total</dt><dd>{counter.handled.completed}</dd></div>
        <div><dt>No-show total</dt><dd>{counter.handled.no_show}</dd></div></dl>
    </section>
  </div>
}

export function OperatorDashboard() {
  return <StaffDashboard<Workspace> role="operator" title="Live queues">{(data, busy, mutate) =>
    data.counters.length ? <CounterDesk counters={data.counters} busy={busy} mutate={mutate} /> :
      <p className="staff-card">You have no counter assignment at an active branch. Ask an organization administrator to assign a counter.</p>
  }</StaffDashboard>
}

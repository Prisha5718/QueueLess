import { BellRing, CircleCheck, CircleX, Clock3, ListOrdered, MapPin, Ticket, UserRound } from 'lucide-react'
import type { TokenStatus } from './simulatorApi'

export const tokenLabels: Record<TokenStatus, string> = {
  waiting: 'Waiting', called: 'Called', in_service: 'In service',
  completed: 'Completed', cancelled: 'Cancelled', no_show: 'No show',
}

const visuals = {
  waiting: [Clock3, 'Your place is held in the queue.'],
  called: [BellRing, 'It’s your turn. Please proceed to your assigned counter.'],
  in_service: [UserRound, 'Your service is currently in progress.'],
  completed: [CircleCheck, 'Your service has been completed.'],
  cancelled: [CircleX, 'Your token has been cancelled.'],
  no_show: [CircleX, 'You missed your turn. Join again if you still need assistance.'],
} as const

export function TokenBadge({ status }: { status: TokenStatus }) {
  const [Icon] = visuals[status]
  return <span className={'token-badge status-' + status}><Icon size={15} aria-hidden="true" />{tokenLabels[status]}</span>
}

type TokenFields = {
  number: string; status: TokenStatus; position: number | null; estimated_wait_minutes: number | null
}

export function DigitalToken({ token, organization, service, location, counter, example, label }: {
  token: TokenFields; organization: string; service: string; location?: string;
  counter?: string; example?: boolean; label: string
}) {
  const waiting = token.status === 'waiting'
  const wait = token.estimated_wait_minutes
  return <article className={'token-card digital-token' + (example ? ' token-example' : '')} aria-label={label}>
    <div className="token-business">
      <span className="tile-icon"><Ticket size={20} aria-hidden="true" /></span>
      <div><strong>{organization}</strong><small>{service}</small>
        {location && <small className="token-location"><MapPin size={13} aria-hidden="true" /> {location}</small>}
      </div>
    </div>
    <div className="token-number"><div><small>Digital token</small><strong>{token.number}</strong></div>
      <TokenBadge status={token.status} /></div>
    {waiting && <dl className="token-metrics">
      {token.position !== null && <>
        <div><dt><ListOrdered size={16} aria-hidden="true" /> Queue position</dt><dd>#{token.position}</dd></div>
        {!example && <div><dt><UserRound size={15} aria-hidden="true" /> Customers ahead</dt><dd>{token.position - 1}</dd></div>}
      </>}
      <div><dt><Clock3 size={16} aria-hidden="true" /> Estimated wait</dt>
        <dd>{wait === null ? 'Unavailable' : `~${wait} min`}</dd></div>
    </dl>}
    {counter && <p className="token-counter">Assigned counter <strong>{counter}</strong></p>}
    {!example && <p className="token-instruction" role="status">
      {waiting && wait === 0 ? 'You may be served shortly. Wait for your token to be called.'
        : waiting && wait === null ? 'No eligible counter is operating. Refresh for updates.'
        : visuals[token.status][1]}
    </p>}
  </article>
}

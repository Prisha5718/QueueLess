import { Bell } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'

export type NotificationItem = {
  id: string; token_id: string; kind: string; number: string; counter_name: string | null; created_at: string; read_at: string | null
}
export type Inbox = { notifications: NotificationItem[]; unread: number }

const categories: Record<string, string> = {
  joined: 'Token issued', approaching: 'Your turn is approaching', called: 'Your token was called',
  in_service: 'Service started', completed: 'Service completed', cancelled: 'Token cancelled', no_show: 'Marked no-show',
}

const preference = 'queueless-browser-notifications'

function browserPermission() {
  return window.isSecureContext && 'Notification' in window ? Notification.permission : 'unsupported'
}

function deliver(item: NotificationItem, subject: string, signal: AbortSignal) {
  const key = 'queueless-notification-seen-' + subject
  const send = () => {
    if (signal.aborted) return
    try {
      const seen: string[] = JSON.parse(localStorage.getItem(key) ?? '[]')
      if (seen.includes(item.id) || localStorage.getItem(preference) !== 'yes' || browserPermission() !== 'granted') return
      localStorage.setItem(key, JSON.stringify([...seen.slice(-99), item.id]))
      new Notification('QueueLess', { body: 'You have a queue update. Open QueueLess to view it.', tag: item.id })
    } catch {
      // In-app history remains available if the browser blocks delivery or storage.
    }
  }
  if (navigator.locks) void navigator.locks.request('queueless-browser-notice', send).catch(() => {})
  else send()
}

export function Notifications({ inbox, subject, busy, mark, error, calledTokens }: {
  inbox: Inbox | null; subject: string; busy: boolean; mark: (id?: string) => void; error: boolean; calledTokens: string[]
}) {
  const [open, setOpen] = useState(false)
  const [permission, setPermission] = useState(browserPermission)
  const [enabled, setEnabled] = useState(() => localStorage.getItem(preference) === 'yes')
  const [permissionError, setPermissionError] = useState(false)
  const announced = useRef(new Set<string>())
  const deliveries = useRef<AbortController | null>(null)
  const baseline = useRef(Date.now())
  const panel = useId()
  const latest = inbox?.notifications.find(item => item.kind === 'called' && calledTokens.includes(item.token_id))

  useEffect(() => {
    const controller = new AbortController()
    deliveries.current = controller
    return () => controller.abort()
  }, [subject, enabled, permission])

  useEffect(() => {
    if (!inbox || !enabled || permission !== 'granted') return
    for (const item of inbox.notifications) {
      if (item.read_at || new Date(item.created_at).getTime() < baseline.current || announced.current.has(item.id)) continue
      if (deliveries.current) deliver(item, subject, deliveries.current.signal)
    }
    announced.current = new Set(inbox.notifications.map(item => item.id))
  }, [enabled, inbox, permission, subject])

  async function enable() {
    try {
      setPermissionError(false)
      const result = await Notification.requestPermission()
      setPermission(result)
      if (result === 'granted') {
        baseline.current = Date.now()
        localStorage.setItem(preference, 'yes')
        setEnabled(true)
      }
    } catch {
      setPermissionError(true)
    }
  }

  return <aside className="customer-panel notification-panel" aria-label="Queue notifications">
    <button type="button" className="button outline" aria-expanded={open} aria-controls={panel} onClick={() => setOpen(!open)}>
      <Bell size={18} aria-hidden="true" /> Notifications {inbox?.unread ? `(${inbox.unread} unread)` : ''}
    </button>
    {latest && <p role="status" className="notification-called"><strong>{latest.number} was called.</strong>
      {latest.counter_name && <> Please proceed to {latest.counter_name}.</>}</p>}
    <div id={panel} hidden={!open}>
      {error && <p role="alert">Notifications could not be loaded. Try refreshing.</p>}
      {!error && !inbox && <p role="status">Loading notifications…</p>}
      {inbox && <>
        <button type="button" className="button outline" disabled={busy || !inbox.unread} onClick={() => mark()}>
          Mark all as read
        </button>
        {inbox.notifications.length === 0 && <p>No queue notifications yet.</p>}
        <ul className="notification-list">
          {inbox.notifications.map(item => <li key={item.id}>
            <strong>{categories[item.kind] ?? 'Queue update'} · {item.number}</strong>
            {item.kind === 'approaching' && <p>Two or fewer customers are ahead of you.</p>}
            {item.counter_name && <p>Counter {item.counter_name}</p>}
            <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time>
            {item.read_at ? <span>Read</span> : <button type="button" disabled={busy}
              onClick={() => mark(item.id)} aria-label={`Mark ${categories[item.kind]} for ${item.number} as read`}>Mark as read</button>}
          </li>)}
        </ul>
      </>}
      {permission === 'unsupported' ? <p>Browser alerts are unavailable here.</p> :
        permission === 'denied' ? <p>Browser alerts are blocked in your browser settings.</p> :
          enabled && permission === 'granted' ? <button className="button outline" onClick={() => {
            localStorage.removeItem(preference)
            setEnabled(false)
          }}>Disable browser alerts</button> : <button className="button outline" onClick={() => void enable()}>Enable browser alerts</button>}
      {permissionError && <p role="alert">Browser alert permission could not be requested.</p>}
      <p>Browser alerts work while QueueLess is open.</p>
    </div>
  </aside>
}

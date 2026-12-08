import { hosted } from './deployment'
import { AdminDashboard } from './AdminDashboard'
import { OperatorDashboard } from './OperatorDashboard'
import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Building2, ListOrdered, Ticket, UserRound } from 'lucide-react'
import { api, ApiError, type Token } from './api'
import { DigitalToken } from './DigitalToken'
import { CustomerDashboard } from './CustomerDashboard'
import { Account, AccountNavigation, AuthForm, AuthProvider, ResetPassword, Unauthorized, useAuth } from './Auth'
import { Simulator } from './Simulator'
import { BusinessDetails, BusinessSearch, BusinessSetup } from './Business'
import './styles.css'
import './product.css'

function Wordmark() {
  return <Link to="/" className="brand" aria-label="QueueLess home"><span className="brand-icon"><ListOrdered size={19} /></span>Queue<span>Less</span></Link>
}

function Header() {
  const { session, profile } = useAuth()
  const roles = profile?.memberships.flatMap(item => item.roles) ?? []
  return <header className="site-header"><div className="shell nav product-nav">
    <Wordmark />
    <nav aria-label="Main navigation">
      <Link to="/businesses">Find a business</Link>
      {session && <Link to="/account/customer">My queues</Link>}
      {session && roles.includes('operator') && <Link to="/account/operator">Operator</Link>}
      {session && roles.includes('organization_admin') && <Link to="/account/admin">Manage</Link>}
    </nav>
    <div className="nav-actions"><AccountNavigation />{!session && <Link to="/register" className="button primary small">Create account</Link>}</div>
  </div></header>
}

function TokenCard({ token, example = false }: { token: Token; example?: boolean }) {
  return <DigitalToken token={token} organization={example ? 'Your queue' : 'Studio North'}
    service={example ? 'Walk-in appointment' : 'Walk-in service'}
    label={example ? 'Example digital token' : 'Your digital token'} example={example} />
}

function Landing() {
  const { session } = useAuth()
  return <main id="main" className="product-home">
    <section className="shell product-hero">
      <div>
        <h1>Your time matters.<br /><em>Skip the wait.</em></h1>
        <p className="intro">Join a queue before you arrive, track your turn in real time, and spend less time waiting.</p>
        <div className="actions">
          <Link to={session ? '/businesses' : '/login'} className="button primary">{session ? 'Find a business' : 'Login'} <ArrowRight size={18} /></Link>
          <Link to={session ? '/account/customer' : '/register'} className="button outline">{session ? 'My queues' : 'Create account'}</Link>
        </div>
      </div>
      <figure className="product-preview">
        <TokenCard token={{ id: '', number: 'QLS-014', status: 'waiting', position: 3, estimated_wait_minutes: 8 }} example />
        <figcaption>Illustrative token · example wait time</figcaption>
      </figure>
    </section>
    <section className="shell entry-options" aria-label="Choose your workspace">
      <Link to={session ? '/account/customer' : '/login'}><span className="tile-icon"><UserRound size={21} /></span>
        <span><strong>I’m a customer</strong><small>Find businesses, join queues and track your turn.</small></span><ArrowRight size={18} /></Link>
      <Link to="/operator/login"><span className="tile-icon"><Building2 size={21} /></span>
        <span><strong>I’m a business operator</strong><small>Manage your business, customers and service queues.</small></span><ArrowRight size={18} /></Link>
    </section>
  </main>
}

function Demo() {
  const [token, setToken] = useState<Token | null>(null)
  const [status, setStatus] = useState('Checking API…')
  const [persisted, setPersisted] = useState(false)
  const [queue, setQueue] = useState<{ waiting: number; counters: number } | null>(null)
  const [pending, setPending] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  function saveToken(next: Token) {
    sessionStorage.setItem('qls-token', next.id)
    setToken(next)
  }

  async function refresh() {
    const health = await api.health().catch((failure: unknown) => {
      setStatus('API unavailable')
      throw failure
    })
    setPersisted(health.storage === 'postgres')
    setStatus(health.environment === 'production' ? 'Demo disabled' : 'API connected')
    const id = sessionStorage.getItem('qls-token')
    const snapshot = await api.salonSnapshot(id)
    setQueue(snapshot)
    setToken(snapshot.token)
    if (id && !snapshot.token) {
      sessionStorage.removeItem('qls-token')
      setNotice('That token has expired. You can join again.')
    }
  }

  async function run(operation: () => Promise<void>) {
    setPending(true)
    setError('')
    setNotice('')
    try {
      await operation()
    } catch (failure) {
      if (failure instanceof ApiError && (failure.status === 0 || failure.status >= 500)) {
        setStatus('API unavailable')
      }
      setError(failure instanceof Error ? failure.message : 'The request failed.')
    } finally {
      setPending(false)
    }
  }

  useEffect(() => { void run(refresh) }, [])

  return <main id="main" className="demo-page"><div className="shell demo-grid">
    <section>
      <Link to="/" className="text-link"><ArrowLeft size={17} /> Back to home</Link>
      <p className="eyebrow">Interactive demonstration</p><h1>Take a digital token.</h1>
      <p className="intro">Try the walk-in queue for Studio North, a fictional salon. {persisted
        ? 'This demo stores queue state in PostgreSQL.' : 'In-memory queue state resets when the backend restarts.'}</p>
      <div className="demo-status" role="status">{status}</div>
      {queue && <dl className="demo-summary">
        <div><dt>Total waiting customers</dt><dd>{queue.waiting}</dd></div>
        <div><dt>Available counters</dt><dd>{queue.counters}</dd></div>
      </dl>}
      <p className="demo-summary-note">The total includes your token while it is waiting.</p>
      <div className="actions">
        {token?.status === 'waiting'
          ? <button className="button outline" disabled={pending} onClick={() => void run(async () => { saveToken(await api.cancel(token.id)); await refresh() })}>Cancel token</button>
          : <button className="button primary" disabled={pending} onClick={() => void run(async () => {
            const participant = sessionStorage.getItem('qls-participant') || crypto.randomUUID()
            sessionStorage.setItem('qls-participant', participant)
            saveToken(await api.join(participant))
            await refresh()
          })}>Join demo queue <ArrowRight size={18} /></button>}
        <button className="button outline" disabled={pending} onClick={() => void run(refresh)}>Refresh</button>
      </div>
      <p className="demo-simulator-link"><Link to="/dev/simulator" className="text-link">Explore the multi-service simulator <ArrowRight size={17} /></Link></p>
      {pending && <p role="status">Updating queue…</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
    <div className="demo-token">{token ? <TokenCard token={token} /> : <div className="empty-token"><Ticket size={29} /><h2>Your token will appear here</h2><p>Join the queue to see your position and estimated wait.</p></div>}</div>
  </div></main>
}

function Info({ title, children }: { title: string; children: string }) {
  return <main id="main" className="shell section info-page"><h1>{title}</h1><p>{children}</p><Link className="text-link" to="/businesses">Find a business <ArrowRight size={17} /></Link></main>
}

function App() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [pathname, hash])
  return <><a className="skip-link" href="#main">Skip to content</a><Header /><Routes>
    <Route path="/" element={<Landing />} />
    <Route path="/dev/demo" element={hosted ? <Info title="Local demonstration">The interactive salon demo is available from a local QueueLess development checkout.</Info> : <Demo />} />
    <Route path="/dev/simulator" element={hosted ? <Info title="Local simulator">The interactive college simulator is available from a local QueueLess development checkout.</Info> : <Simulator />} />
    <Route path="/login" element={<AuthForm key="login" />} />
    <Route path="/register" element={<AuthForm key="register" register />} />
    <Route path="/operator/login" element={<AuthForm key="operator-login" operator />} />
    <Route path="/operator/register" element={<AuthForm key="operator-register" operator register />} />
    <Route path="/reset-password" element={<ResetPassword />} />
    <Route path="/business/setup" element={<BusinessSetup />} />
    <Route path="/businesses" element={<BusinessSearch />} />
    <Route path="/businesses/:id" element={<BusinessDetails />} />
    <Route path="/account" element={<Account />} />
    <Route path="/account/customer" element={<CustomerDashboard />} />
    <Route path="/account/operator" element={<OperatorDashboard />} />
    <Route path="/account/admin" element={<AdminDashboard />} />
    <Route path="/unauthorized" element={<Unauthorized />} />
    <Route path="/privacy" element={<Info title="Privacy">{hosted ? "Your browser stores your authentication session. Queue data is available to authorized members of your organization. Sign out on shared devices." : "The demo stores a random participant identifier and token ID in this tab. In-memory state resets on restart, while PostgreSQL retains demo history. Use fictional data."}</Info>} />
    <Route path="*" element={<Info title="Page not found">Return home using the navigation.</Info>} />
  </Routes></>
}

createRoot(document.getElementById('root')!).render(<StrictMode><BrowserRouter><AuthProvider><App /></AuthProvider></BrowserRouter></StrictMode>)

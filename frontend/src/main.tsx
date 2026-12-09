import { hosted } from './deployment'
import { AdminDashboard } from './AdminDashboard'
import { OperatorDashboard } from './OperatorDashboard'
import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, NavLink, Navigate, Route, Routes, useLocation, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Building2, ListOrdered, Ticket, UserRound } from 'lucide-react'
import { api, ApiError, type Token } from './api'
import { DigitalToken } from './DigitalToken'
import { CustomerDashboard } from './CustomerDashboard'
import { Account, AuthForm, AuthProvider, ResetPassword, Unauthorized, useAuth } from './Auth'
import { Simulator } from './Simulator'
import { BusinessDetails, BusinessSearch, BusinessSetup } from './Business'
import './styles.css'
import './product.css'
import './design.css'

function Wordmark() {
  return <Link to="/" className="brand" aria-label="QueueLess home"><span className="brand-icon"><ListOrdered size={19} /></span>Queue<span>Less</span></Link>
}

function Header() {
  const { pathname, search } = useLocation()
  const { session, profile } = useAuth()
  const organization = new URLSearchParams(search).get('organization')
  const businessQuery = organization ? '?organization=' + encodeURIComponent(organization) : ''
  const canOperate = profile?.memberships.some(item => item.roles.includes('operator'))
  const canManage = profile?.memberships.some(item => item.roles.includes('organization_admin'))
  const customer = pathname.startsWith('/customer') && !/\/(login|register)$/.test(pathname)
  const business = pathname.startsWith('/business/') && !/\/(login|register|setup)$/.test(pathname)
  return <header className="site-header"><div className="shell nav product-nav">
    <Wordmark />
    {session && customer && <nav aria-label="Customer navigation" className="workspace-tabs">
      <NavLink to="/customer/discover">Find a business</NavLink><NavLink to="/customer/queues">My queues</NavLink>
      <NavLink to="/customer/history">History</NavLink><NavLink to="/customer/notifications">Notifications</NavLink>
      <NavLink to="/customer/profile">Profile</NavLink>
    </nav>}
    {session && business && <nav aria-label="Business navigation" className="workspace-tabs">
      {canOperate && <NavLink to={'/business/queues' + businessQuery}>Live queues</NavLink>}
      {canManage && <>
        <NavLink to={'/business/catalog' + businessQuery}>Services &amp; counters</NavLink>
        <NavLink to={'/business/staff' + businessQuery}>Staff</NavLink>
        <NavLink to={'/business/analytics' + businessQuery}>Analytics</NavLink>
        <NavLink to={'/business/settings' + businessQuery}>Settings</NavLink>
      </>}
      <NavLink to="/business/profile">Account</NavLink>
    </nav>}
  </div></header>
}

function BusinessEntry() {
  const { session, loading, profile } = useAuth()
  if (loading) return <main id="main" className="shell product-page"><p role="status">Opening workspace…</p></main>
  if (!session) return <Navigate to="/business/login" replace />
  if (profile?.memberships.some(org => org.roles.includes('operator'))) return <Navigate to="/business/queues" replace />
  if (profile?.memberships.some(org => org.roles.includes('organization_admin'))) return <Navigate to="/business/settings" replace />
  return <Navigate to="/business/login" replace />
}

function LegacyBusiness() {
  const { id } = useParams()
  return <Navigate to={'/customer/businesses/' + id} replace />
}

function TokenCard({ token, example = false }: { token: Token; example?: boolean }) {
  return <DigitalToken token={token} organization={example ? 'Your queue' : 'Studio North'}
    service={example ? 'Walk-in appointment' : 'Walk-in service'}
    label={example ? 'Example digital token' : 'Your digital token'} example={example} />
}

function Landing() {
  return <main id="main" className="product-home">
    <section className="shell product-hero">
      <div className="hero-copy">
        <h1>Skip the line.<br /><em>Keep your turn.</em></h1>
        <p className="intro">Join queues from anywhere and know when to arrive. Give your team one place to manage the people waiting.</p>
        <div className="actions">
          <Link to="/customer/login" className="button primary"><UserRound size={18} /> Join as a Customer <ArrowRight size={17} /></Link>
          <Link to="/business/login" className="button outline"><Building2 size={18} /> Join as a Business</Link>
        </div>
      </div>
      <figure className="product-preview">
        <div className="preview-ticket">
          <TokenCard token={{ id: '', number: 'QLS-014', status: 'waiting', position: 3, estimated_wait_minutes: 8 }} example />
          <div className="preview-track" aria-hidden="true"><span>Join remotely</span><span>Track your place</span><span>Get called</span></div>
        </div>
        <figcaption>Example digital ticket</figcaption>
      </figure>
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
  return <main id="main" className="shell section info-page"><h1>{title}</h1><p>{children}</p><Link className="text-link" to="/customer/discover">Find a business <ArrowRight size={17} /></Link></main>
}

function App() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [pathname, hash])
  return <><a className="skip-link" href="#main">Skip to content</a><Header /><Routes>
    <Route path="/" element={<Landing />} />
    {import.meta.env.DEV && !hosted && <Route path="/dev/demo" element={<Demo />} />}
    {import.meta.env.DEV && !hosted && <Route path="/dev/simulator" element={<Simulator />} />}
    <Route path="/customer/login" element={<AuthForm key="customer-login" />} />
    <Route path="/customer/register" element={<AuthForm key="customer-register" register />} />
    <Route path="/business/login" element={<AuthForm key="business-login" operator />} />
    <Route path="/business/register" element={<AuthForm key="business-register" operator register />} />
    <Route path="/reset-password" element={<ResetPassword />} />
    <Route path="/business/setup" element={<BusinessSetup />} />
    <Route path="/business" element={<BusinessEntry />} />
    <Route path="/business/queues" element={<OperatorDashboard />} />
    <Route path="/business/catalog" element={<AdminDashboard view="catalog" />} />
    <Route path="/business/staff" element={<AdminDashboard view="staff" />} />
    <Route path="/business/analytics" element={<AdminDashboard view="analytics" />} />
    <Route path="/business/settings" element={<AdminDashboard view="settings" />} />
    <Route path="/business/profile" element={<Account business />} />
    <Route path="/customer" element={<CustomerDashboard />} />
    <Route path="/customer/discover" element={<BusinessSearch />} />
    <Route path="/customer/businesses/:id" element={<BusinessDetails />} />
    <Route path="/customer/queues" element={<CustomerDashboard view="queues" />} />
    <Route path="/customer/history" element={<CustomerDashboard view="history" />} />
    <Route path="/customer/notifications" element={<CustomerDashboard view="notifications" />} />
    <Route path="/customer/profile" element={<Account />} />
    <Route path="/login" element={<AuthForm key="legacy-login" />} />
    <Route path="/register" element={<AuthForm key="legacy-register" register />} />
    <Route path="/operator/login" element={<AuthForm key="legacy-operator-login" operator />} />
    <Route path="/operator/register" element={<Navigate to="/business/register" replace />} />
    <Route path="/businesses" element={<Navigate to="/customer/discover" replace />} />
    <Route path="/businesses/:id" element={<LegacyBusiness />} />
    <Route path="/account" element={<Navigate to="/customer/profile" replace />} />
    <Route path="/account/customer" element={<Navigate to="/customer/queues" replace />} />
    <Route path="/account/operator" element={<Navigate to="/business/queues" replace />} />
    <Route path="/account/admin" element={<Navigate to="/business/settings" replace />} />
    <Route path="/unauthorized" element={<Unauthorized />} />
    <Route path="/privacy" element={<Info title="Privacy">QueueLess uses your account to protect your tickets, history, and notifications. The public catalog lists business information. Assigned staff see the ticket details they need to manage their queues. Sign out when using a shared device.</Info>} />
    <Route path="*" element={<Info title="Page not found">Return home using the navigation.</Info>} />
  </Routes></>
}

createRoot(document.getElementById('root')!).render(<StrictMode><BrowserRouter><AuthProvider><App /></AuthProvider></BrowserRouter></StrictMode>)

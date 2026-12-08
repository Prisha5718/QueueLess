import { entryPath, hosted } from './deployment'
import { AdminDashboard } from './AdminDashboard'
import { OperatorDashboard } from './OperatorDashboard'
import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router-dom'
import { ArrowDown, ArrowLeft, ArrowRight, Building2, CalendarDays, Check, Clock3, GraduationCap, HeartPulse, Landmark, ListOrdered, MapPin, Scissors, Search, Ticket, Wrench } from 'lucide-react'
import { api, ApiError, type Token } from './api'
import { DigitalToken } from './DigitalToken'
import { CustomerDashboard } from './CustomerDashboard'
import { Account, AccountNavigation, AuthForm, AuthProvider, Unauthorized } from './Auth'
import { Simulator } from './Simulator'
import './styles.css'

const categories = [
  { name: 'Salons', icon: Scissors }, { name: 'College offices', icon: GraduationCap },
  { name: 'Service centres', icon: Wrench }, { name: 'Clinics', icon: HeartPulse },
  { name: 'Events', icon: CalendarDays }, { name: 'Banks', icon: Landmark },
]

const steps = [
  { title: 'Find a business', text: 'Choose a location and the service you need.', icon: Search },
  { title: 'Join its queue', text: 'Get a digital token and keep it on your phone.', icon: Ticket },
  { title: 'Track your turn', text: 'Check your position and estimated wait.', icon: ListOrdered },
  { title: 'Arrive when needed', text: 'Head over when it’s nearly your turn.', icon: MapPin },
]

const faqs = [
  ['How do I join a queue?', 'Sign in and open a customer workspace for an organization that granted you access.'],
  ['What is a digital token?', 'It’s your place in a queue, identified by a number you can view on your device.'],
  ['How is my wait estimated?', 'QueueLess estimates waits using people ahead, eligible counters, and typical service duration.'],
  ['What happens if I miss my turn?', 'An assigned operator can mark a called token as a no-show.'],
  ['Can I cancel a token?', 'Yes. Open your digital token and select Cancel token while the queue allows it.'],
  ['Can I register my business?', 'Business registration is planned for a later release.'],
]

function Wordmark() {
  return <Link to="/" className="brand" aria-label="QueueLess home"><span className="brand-icon"><ListOrdered size={19} /></span>Queue<span>Less</span></Link>
}

function Header() {
  return <header className="site-header"><div className="shell nav">
    <Wordmark />
    <nav aria-label="Main navigation">
      <Link to="/">Home</Link><Link to="/#how">How it works</Link>
      <Link to="/#explore">Use cases</Link>{!hosted && <Link to="/simulator">Simulator</Link>}<Link to="/#business">For businesses</Link>
    </nav>
    <div className="nav-actions"><AccountNavigation /><Link to={entryPath} className="button primary small">Get started <ArrowRight size={15} /></Link></div>
  </div></header>
}

function Footer() {
  return <footer><div className="shell footer">
    <Wordmark /><p>Virtual queue management prototype</p>
    <nav aria-label="Footer navigation"><Link to="/#faq">FAQ</Link><Link to="/privacy">Privacy</Link></nav>
  </div></footer>
}

const sample: Token = { id: '', number: 'QLS-014', status: 'waiting', position: 3, estimated_wait_minutes: 8 }

function TokenCard({ token, example = false }: { token: Token; example?: boolean }) {
  return <DigitalToken token={token} organization="Studio North" service="Walk-in service"
    label={example ? 'Example digital token' : 'Your digital token'} example={example} />
}

function Landing() {
  return <main id="main">
    <section className="hero">
      <div className="shell hero-grid">
        <div className="hero-copy">
          <p className="eyebrow"><span /> Virtual queue management</p>
          <h1>Stop waiting in line.<br /><em>Start living<br className="hero-break" /> your time.</em></h1>
          <p className="intro">Join a virtual queue, check your place from your phone, and arrive when it’s nearly your turn.</p>
          <div className="actions"><Link to={entryPath} className="button primary">{hosted ? "Open your account" : "Try the live demo"} <ArrowRight size={19} /></Link><Link to="/#business" className="button outline">For businesses</Link></div>
        </div>
        <div className="hero-visual">
          <div className="preview-label"><Ticket size={15} /> Example token</div>
          <TokenCard token={sample} example />
          <p><Check size={16} /> Example data for a fictional business</p>
        </div>
      </div>
    </section>
    <section className="problem"><div className="shell problem-grid">
      <div><p className="eyebrow">The problem</p><h2>A queue shouldn’t take over your day.</h2></div>
      <p>In a physical line, it’s hard to tell how long you’ll wait or whether you have time to step away. A digital token gives you a place in line and an estimate you can check from anywhere.</p>
      <Link to="/#how" className="round-link" aria-label="See how it works"><ArrowDown size={21} /></Link>
    </div></section>
    <section className="shell section" id="how">
      <p className="eyebrow">How it works</p><h2>From joining to your turn.</h2>
      <div className="step-grid">{steps.map(({ title, text, icon: Icon }) => <article key={title}><span className="tile-icon"><Icon size={21} /></span><h3>{title}</h3><p>{text}</p></article>)}</div>
    </section>
    <section className="section categories" id="explore"><div className="shell">
      <h2>Where virtual queues fit</h2><p className="section-copy">Potential uses for QueueLess across walk-in services.</p>
      <div className="category-grid">{categories.map(({ name, icon: Icon }) => <div key={name}><Icon size={22} /><strong>{name}</strong></div>)}</div>
    </div></section>
    <section className="shell section benefit-grid" id="business">
      <article><span className="tile-icon"><Clock3 size={22} /></span><h2>For customers</h2><p>Spend less time standing in line. Use a digital token to see your place, plan around the wait and check for updates as your turn approaches.</p><Link to={entryPath} className="text-link">{hosted ? "Open your account" : "Try the demo"} <ArrowRight size={17} /></Link></article>
      <article><span className="tile-icon"><Building2 size={22} /></span><h2>For businesses</h2><p>Configure service queues, coordinate counters, and review historical demand and wait times.</p></article>
    </section>
    <section className="section faq" id="faq"><div className="shell faq-grid">
      <div><p className="eyebrow">FAQ</p><h2>Common questions</h2></div>
      <div>{faqs.map(([question, answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</div>
    </div></section>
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
      <p className="demo-simulator-link"><Link to="/simulator" className="text-link">Explore the multi-service simulator <ArrowRight size={17} /></Link></p>
      {pending && <p role="status">Updating queue…</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
    <div className="demo-token">{token ? <TokenCard token={token} /> : <div className="empty-token"><Ticket size={29} /><h2>Your token will appear here</h2><p>Join the queue to see your position and estimated wait.</p></div>}</div>
  </div></main>
}

function Info({ title, children }: { title: string; children: string }) {
  return <main id="main" className="shell section info-page"><h1>{title}</h1><p>{children}</p><Link className="text-link" to={entryPath}>{hosted ? "Open your account" : "Open the live demo"} <ArrowRight size={17} /></Link></main>
}

function App() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [pathname, hash])
  return <><a className="skip-link" href="#main">Skip to content</a><Header /><Routes>
    <Route path="/" element={<Landing />} />
    <Route path="/demo" element={hosted ? <Info title="Local demonstration">The interactive salon demo is available from a local QueueLess development checkout.</Info> : <Demo />} />
    <Route path="/simulator" element={hosted ? <Info title="Local simulator">The interactive college simulator is available from a local QueueLess development checkout.</Info> : <Simulator />} />
    <Route path="/login" element={<AuthForm key="login" />} />
    <Route path="/register" element={<AuthForm key="register" register />} />
    <Route path="/account" element={<Account />} />
    <Route path="/account/customer" element={<CustomerDashboard />} />
    <Route path="/account/operator" element={<OperatorDashboard />} />
    <Route path="/account/admin" element={<AdminDashboard />} />
    <Route path="/unauthorized" element={<Unauthorized />} />
    <Route path="/privacy" element={<Info title="Privacy">{hosted ? "Your browser stores your authentication session. Queue data is available to authorized members of your organization. Sign out on shared devices." : "The demo stores a random participant identifier and token ID in this tab. In-memory state resets on restart, while PostgreSQL retains demo history. Use fictional data."}</Info>} />
    <Route path="*" element={<Info title="Page not found">Return home using the navigation.</Info>} />
  </Routes><Footer /></>
}

createRoot(document.getElementById('root')!).render(<StrictMode><BrowserRouter><AuthProvider><App /></AuthProvider></BrowserRouter></StrictMode>)

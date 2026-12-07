import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router-dom'
import { ArrowDown, ArrowLeft, ArrowRight, Building2, CalendarDays, Check, Clock3, GraduationCap, HeartPulse, Landmark, ListOrdered, MapPin, Scissors, Search, Ticket, Wrench } from 'lucide-react'
import { api, ApiError, type Token } from './api'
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
  ['How do I join a queue?', 'Open the demo and select Join demo queue. Business discovery is planned for a later release.'],
  ['What is a digital token?', 'It’s your place in a queue, identified by a number you can view on your device.'],
  ['How is my wait estimated?', 'The demo groups the people ahead into batches based on the number of counters and multiplies the batch count by the service time.'],
  ['What happens if I miss my turn?', 'The demo does not call tokens. In the planned product, each business will set its missed-turn policy.'],
  ['Can I cancel a token?', 'Yes. Open the demo and select Cancel token to remove your waiting token.'],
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
      <Link to="/#explore">Explore businesses</Link><Link to="/simulator">Simulator</Link><Link to="/#business">For businesses</Link>
    </nav>
    <div className="nav-actions"><Link to="/login" className="login-link">Login</Link><Link to="/demo" className="button primary small">Get started <ArrowRight size={15} /></Link></div>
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
  return <article className="token-card" aria-label={example ? 'Example digital token' : 'Your digital token'}>
    <div className="token-business">
      <span className="tile-icon"><Scissors size={20} /></span>
      <div><strong>Studio North</strong><small>Fictional salon · Walk-in service</small></div>
    </div>
    <div className="token-number"><div><small>Digital token</small><strong>{token.number}</strong></div>
      <span className={'pill ' + token.status}><span />{token.status === 'waiting' ? 'In queue' : 'Cancelled'}</span></div>
    <dl className="token-metrics">
      <div><dt><ListOrdered size={16} /> Queue position</dt><dd>{token.position === null ? '—' : '#' + token.position}</dd></div>
      <div><dt><Clock3 size={16} /> Estimated wait</dt><dd>{token.estimated_wait_minutes === null ? '—' : `~${token.estimated_wait_minutes} min`}</dd></div>
    </dl>
  </article>
}

function Landing() {
  return <main id="main">
    <section className="hero">
      <div className="shell hero-grid">
        <div className="hero-copy">
          <p className="eyebrow"><span /> Virtual queue management</p>
          <h1>Stop waiting in line.<br /><em>Start living<br className="hero-break" /> your time.</em></h1>
          <p className="intro">Join a virtual queue, check your place from your phone, and arrive when it’s nearly your turn.</p>
          <div className="actions"><Link to="/demo" className="button primary">Try the live demo <ArrowRight size={19} /></Link><Link to="/#business" className="button outline">For businesses</Link></div>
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
      <h2>Where virtual queues fit</h2><p className="section-copy">Potential uses for QueueLess. The live demo uses a fictional salon.</p>
      <div className="category-grid">{categories.map(({ name, icon: Icon }) => <div key={name}><Icon size={22} /><strong>{name}</strong></div>)}</div>
    </div></section>
    <section className="shell section benefit-grid" id="business">
      <article><span className="tile-icon"><Clock3 size={22} /></span><h2>For customers</h2><p>Spend less time standing in line. Use a digital token to see your place, plan around the wait and check for updates as your turn approaches.</p><Link to="/demo" className="text-link">Try the demo <ArrowRight size={17} /></Link></article>
      <article><span className="tile-icon"><Building2 size={22} /></span><h2>For businesses</h2><p>QueueLess is designed to organize walk-ins, coordinate service counters and show where waits build up. Counter tools and service analytics are planned.</p></article>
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
  const [waiting, setWaiting] = useState<number | null>(null)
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
    setStatus(health.environment === 'production' ? 'Demo disabled' : 'API connected')
    setWaiting((await api.queue()).waiting)
    const id = sessionStorage.getItem('qls-token')
    if (id) {
      try {
        setToken(await api.token(id))
      } catch (failure) {
        if (!(failure instanceof ApiError) || failure.status !== 404) throw failure
        sessionStorage.removeItem('qls-token')
        setToken(null)
        setNotice('That token has expired. You can join again.')
      }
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
      <Link to="/simulator" className="text-link">Explore the multi-service simulator <ArrowRight size={17} /></Link>
      <p className="intro">Try the walk-in queue for Studio North, a fictional salon. The queue resets when the backend restarts.</p>
      <div className="demo-status" role="status">{status}{waiting !== null && ` · ${waiting} waiting`}</div>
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
      {pending && <p role="status">Updating queue…</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
    <div className="demo-token">{token ? <TokenCard token={token} /> : <div className="empty-token"><Ticket size={29} /><h2>Your token will appear here</h2><p>Join the queue to see your position and estimated wait.</p></div>}</div>
  </div></main>
}

function Info({ title, children }: { title: string; children: string }) {
  return <main id="main" className="shell section info-page"><h1>{title}</h1><p>{children}</p><Link className="text-link" to="/demo">Open the live demo <ArrowRight size={17} /></Link></main>
}

function App() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [pathname, hash])
  return <><a className="skip-link" href="#main">Skip to content</a><Header /><Routes>
    <Route path="/" element={<Landing />} />
    <Route path="/demo" element={<Demo />} />
    <Route path="/simulator" element={<Simulator />} />
    <Route path="/login" element={<Info title="Login is planned">The current demo uses a random identifier and works without an account.</Info>} />
    <Route path="/privacy" element={<Info title="Demo privacy">The demo stores a random participant identifier and token ID in this tab. Queue state lives in server memory until the backend restarts. Please use the demo without submitting personal information.</Info>} />
    <Route path="*" element={<Info title="Page not found">Return home using the navigation or open the queue demo.</Info>} />
  </Routes><Footer /></>
}

createRoot(document.getElementById('root')!).render(<StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>)

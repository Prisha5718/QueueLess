import { useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowRight, Building2, MapPin, Search, Ticket } from 'lucide-react'
import { request } from './api'
import { useAuth } from './Auth'
import { activationFor, clearActivation } from './activation'

export const categories = ['Salon', 'Clinic', 'Bank', 'Education', 'Public service', 'Other']

type Business = { id: string; name: string; category: string; description: string; enrollment_open: boolean; branch?: { name: string; location: string } }
type Detail = Business & {
  branches: { id: string; name: string; location: string }[]
  services: { id: string; branch_id: string; name: string; description: string; waiting: number; accepting: boolean; operating_counters: number; available_counters: number; estimated_wait_minutes: number | null }[]
  truncated: boolean
}
type Listing = { businesses: Business[]; more: boolean }
type Result<T> = { key: string; value?: T; error?: string }

export function useProductData<T>(path: string, token?: string, revision?: string) {
  const key = JSON.stringify([path, token, revision])
  const [result, setResult] = useState<Result<T>>()
  const [attempt, retry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    void request<T>(path, { signal: controller.signal, cache: 'no-store',
      headers: token ? { Authorization: 'Bearer ' + token } : undefined })
      .then(value => { if (!controller.signal.aborted) setResult({ key, value }) })
      .catch((error: Error) => { if (!controller.signal.aborted) setResult({ key, error: error.message }) })
    return () => controller.abort()
  }, [key, path, token, attempt])
  return { data: result?.key === key ? result.value : undefined,
    error: result?.key === key ? result.error : undefined, retry: () => retry(value => value + 1) }
}

export function BusinessSearch() {
  const [params, setParams] = useSearchParams()
  const { data, error, retry } = useProductData<Listing>('/businesses?' + params.toString())
  const offset = Number(params.get('offset') || 0)
  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const values = new URLSearchParams()
    for (const key of ['q', 'location', 'category', 'open_only']) {
      const value = String(form.get(key) ?? '').trim()
      if (value) values.set(key, value)
    }
    setParams(values)
  }
  function page(next: number) {
    const values = new URLSearchParams(params)
    values.set('offset', String(next))
    setParams(values)
  }
  return <main id="main" className="shell product-page">
    <header><h1>Find a business</h1><p>See which businesses offer online queue enrollment before you head out.</p></header>
    <form className="business-search product-card" key={['q','location','category','open_only'].map(key => params.get(key)).join('|')} onSubmit={search}>
      <label>Business or service<input name="q" placeholder="Name, service or branch" maxLength={100} defaultValue={params.get('q') ?? ''} /></label>
      <label>Location<input name="location" placeholder="City or neighborhood" maxLength={100} defaultValue={params.get('location') ?? ''} /></label>
      <label>Category<select name="category" defaultValue={params.get('category') ?? ''}>
        <option value="">All categories</option>{categories.map(name => <option key={name}>{name}</option>)}
      </select></label>
      <button className="button primary"><Search size={18} /> Search</button>
      <label className="search-open"><input type="checkbox" name="open_only" value="true"
        defaultChecked={params.get('open_only') === 'true'} /> Only show open queues</label>
    </form>
    {error && <div className="product-card"><p role="alert">{error}</p><button className="button outline" onClick={retry}>Retry</button></div>}
    {!data && !error && <p role="status">Finding businesses…</p>}
    {data && <section aria-label="Search results">
      {!data.businesses.length && <div className="product-card"><h2>No businesses found</h2>
        <p>Try a different business name, location, or category.</p></div>}
      <div className="business-results">{data.businesses.map(business => <article className="product-card" key={business.id}>
        <span className="tile-icon"><Building2 size={22} /></span>
        <p className="product-category">{business.category}</p><h2>{business.name}</h2><p>{business.description}</p>
        {business.branch && <p className="product-location"><MapPin size={16} />{business.branch.name}
          {business.branch.location && ' · ' + business.branch.location}</p>}
        <p>{business.enrollment_open ? 'Online enrollment open' : 'Online enrollment closed'}</p>
        <Link className="text-link" to={'/customer/businesses/' + business.id}>View business <ArrowRight size={16} /></Link>
      </article>)}</div>
      <div className="actions">{offset > 0 && <button className="button outline" onClick={() => page(Math.max(0, offset - 20))}>Previous page</button>}
        {data.more && <button className="button outline" onClick={() => page(offset + 20)}>Next page</button>}</div>
    </section>}
  </main>
}

export function BusinessDetails() {
  const { id } = useParams()
  return <Details key={id} id={id ?? ''} />
}

function Details({ id }: { id: string }) {
  const { data, error, retry } = useProductData<Detail>('/businesses/' + id)
  const { session } = useAuth()
  const [branchId, select] = useState('')
  return <main id="main" className="shell product-page">
    <Link className="text-link" to="/customer/discover">Back to search</Link>
    {error && <div className="product-card"><p role="alert">{error}</p><button className="button outline" onClick={retry}>Retry</button></div>}
    {!data && !error && <p role="status">Loading business…</p>}
    {data && <>
      <header><p className="product-category">{data.category}</p><h1>{data.name}</h1><p>{data.description}</p></header>
      {!data.enrollment_open && <p role="status">This business has paused online enrollment.</p>}
      {data.truncated && <p>Showing the first branches and services.</p>}
      {data.branches.length === 0 && <p>This business has no active branches.</p>}
      {data.branches.length > 1 && <label className="staff-field staff-org">Branch
        <select value={branchId} onChange={event => select(event.target.value)}>
          <option value="">All branches</option>{data.branches.map(branch => <option key={branch.id} value={branch.id}>{branch.name}</option>)}
        </select>
      </label>}
      <div className="business-results">{data.branches.filter(branch => !branchId || branch.id === branchId).map(branch => <section className="product-card" key={branch.id}>
        <h2>{branch.name}</h2><p className="product-location"><MapPin size={16} />{branch.location}</p>
        {data.services.filter(service => service.branch_id === branch.id).length === 0 && <p>No active services.</p>}
        {data.services.filter(service => service.branch_id === branch.id).map(service => <div className="business-service" key={service.id}>
          <h3>{service.name}</h3><p>{service.description}</p>
          <p>{service.accepting ? 'Accepting tokens' : 'Queue closed'}</p>
          <dl className="service-metrics">
            <div><dt>Waiting</dt><dd>{service.waiting}</dd></div>
            <div><dt>Counters available</dt><dd>{service.available_counters} of {service.operating_counters}</dd></div>
            <div><dt>Estimated wait</dt><dd>{service.estimated_wait_minutes === null ? 'Unavailable' : `~${service.estimated_wait_minutes} min`}</dd></div>
          </dl>
          {data.enrollment_open && service.accepting && (session
            ? <Join key={session.access_token} token={session.access_token} id={id} service={service.id} />
            : <Link className="button primary" to={'/customer/login?next=' + encodeURIComponent('/customer/businesses/' + id)}>Sign in to join</Link>)}
        </div>)}
      </section>)}</div>
    </>}
  </main>
}

function Join({ id, service, token }: { id: string; service: string; token: string }) {
  const { retry } = useAuth()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [finished, setFinished] = useState(false)
  useEffect(() => {
    if (finished) navigate('/customer/queues?organization=' + id)
  }, [finished, id, navigate])

  async function join() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await request('/businesses/' + id + '/services/' + service + '/enroll', {
        method: 'POST', headers: { Authorization: 'Bearer ' + token },
      })
      retry()
      setFinished(true)
    } catch (failure) {
      setError((failure as Error).message)
      setBusy(false)
    }
  }
  return <><button className="button primary" disabled={busy} onClick={() => void join()}>
    <Ticket size={18} /> {busy ? 'Joining…' : 'Join queue'}</button>
    {error && <p role="alert" className="error">{error}</p>}</>
}

export function BusinessSetup() {
  const { session, loading } = useAuth()
  if (!session) return loading ? <main id="main" className="shell product-page"><p role="status">Restoring session…</p></main>
    : <Navigate to="/business/login?setup=1" replace />
  return <SetupForm key={session.access_token} token={session.access_token} />
}

export function BusinessFields({ name = '', category = '', description = '' }: { name?: string; category?: string; description?: string }) {
  return <>
    <label>Business name<input name="name" required maxLength={100} defaultValue={name} /></label>
    <label>Category<select name="category" required defaultValue={category}>
      <option value="" disabled>Select category</option>{categories.map(value => <option key={value}>{value}</option>)}
    </select></label>
    <label>Business description<textarea name="description" maxLength={500} defaultValue={description} rows={3} /></label>
  </>
}

export function readBusiness(form: FormData) {
  return { name: String(form.get('name')).trim(), category: String(form.get('category')),
    description: String(form.get('description')).trim() }
}

function SetupForm({ token }: { token: string }) {
  const { retry } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState(false)
  const [code, setCode] = useState(() => activationFor(token))
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await request('/businesses/activation', { method: 'POST',
        headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...readBusiness(form), code: code.trim() }),
      })
      clearActivation()
      setCode('')
      setCreated(true)
      retry()
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return <main id="main" className="shell product-page setup-page">
    <header><h1>Set up your business</h1><p>Activate your workspace, configure service queues, then publish when you’re ready.</p></header>
    <ol className="setup-steps" aria-label="Onboarding steps">
      <li aria-current={created ? undefined : 'step'}>Business</li><li>Branch</li><li>Services</li><li>Counters</li><li>Publish</li>
    </ol>
    <section className="product-card">
      {created ? <><h2>Your business workspace is ready</h2><p>Add a branch, services and counters before publishing.</p>
        <Link className="button primary" to="/business/settings">Configure your business <ArrowRight size={17} /></Link></> :
        <form className="product-form" onSubmit={event => void submit(event)}>
          <BusinessFields />
          <label>Business activation code<input name="code" type="password" autoComplete="off" required minLength={40}
            maxLength={150} value={code} onChange={event => setCode(event.target.value)} /></label>
          {error && <p className="error" role="alert">{error}</p>}
          <button type="submit" className="button primary" disabled={busy}>{busy ? 'Activating…' : 'Activate business'} <ArrowRight size={17} /></button>
        </form>}
    </section>
  </main>
}

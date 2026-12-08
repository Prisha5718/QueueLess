import { useState, type FormEvent, type ReactNode } from 'react'
import { Building2, BarChart3, UsersRound } from 'lucide-react'
import { Analytics } from './Analytics'
import { Link } from 'react-router-dom'
import { BusinessFields, readBusiness, useProductData } from './Business'
import { StaffDashboard, type StaffRequest } from './StaffDashboard'

type Branch = { id: string; name: string; location: string; active: boolean }
type Service = { id: string; branch_id: string; name: string; prefix: string; minutes: number; description: string; accepting: boolean; active: boolean; waiting: number }
type Counter = { id: string; branch_id: string; name: string; service_ids: string[]; status: string }
type Member = { user_id: string; roles: ('customer' | 'operator' | 'organization_admin')[] }
type Assignment = { user_id: string; branch_id: string; counter_id: string }
type Workspace = {
  name: string; branches: Branch[]; services: Service[]; counters: Counter[]; assignments: Assignment[]
  tokens: Record<string, number>; operating_counters: number; available_counters: number; members: Member[]
}
type Mutate = (action: (api: StaffRequest) => Promise<unknown>) => void
const statuses = ['waiting', 'called', 'in_service', 'completed', 'cancelled', 'no_show']
const names: Record<string, string> = { in_service: 'In service', no_show: 'No-show', organization_admin: 'Administrator' }
const label = (value: string) => names[value] ?? value[0].toUpperCase() + value.slice(1)
const uuid = '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'

function field(form: FormData, name: string) {
  return String(form.get(name) ?? '')
}

function submit(event: FormEvent<HTMLFormElement>, save: (data: FormData) => void) {
  event.preventDefault()
  save(new FormData(event.currentTarget))
}

function Editor<T extends { id: string; name: string }>({ entity, entries, children }: {
  entity: string; entries: T[]; children: (entry: T | undefined) => ReactNode
}) {
  const [selection, setSelection] = useState('')
  const entry = entries.find(item => item.id === selection)
  return <section id={entity} className="staff-card">
    <h2>{label(entity)} management</h2>
    <label className="staff-field">{label(entity)} to edit<select value={entry?.id ?? ''} onChange={event => setSelection(event.target.value)}>
      <option value="">Create {entity}</option>
      {entries.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
    </select></label>
    <div key={entry?.id ?? 'new'}>{children(entry)}</div>
  </section>
}

function CatalogForm({ entity, entry, busy, mutate, fields, serialize }: {
  entity: string; entry?: { id: string; name: string }; busy: boolean; mutate: Mutate; fields: ReactNode
  serialize: (form: FormData) => object
}) {
  return <form onSubmit={event => submit(event, form => {
    const path = '/admin/' + (entity === 'branch' ? 'branches' : entity + 's') + (entry ? '/' + entry.id : '')
    const body = { name: field(form, 'name'), ...serialize(form) }
    mutate(api => api(path, entry ? 'PUT' : 'POST', body))
  })}>
    <fieldset disabled={busy} className="staff-form">
      <label className="staff-field">{label(entity)} name<input name="name" required maxLength={100} defaultValue={entry?.name} /></label>
      {fields}
      <button className="button primary" type="submit">{entry ? 'Save' : 'Create'} {entity}</button>
    </fieldset>
  </form>
}

function BranchEditor({ data, busy, mutate }: { data: Workspace; busy: boolean; mutate: Mutate }) {
  return <Editor entity="branch" entries={data.branches}>{branch =>
    <CatalogForm entity="branch" entry={branch} busy={busy} mutate={mutate} serialize={form => ({ location: field(form, 'location'), active: form.has('active') })} fields={<>
      <label className="staff-field">Location<input name="location" maxLength={300} defaultValue={branch?.location} /></label>
      <label className="staff-check"><input name="active" type="checkbox" defaultChecked={branch?.active ?? true} /> Active branch</label>
    </>} />
  }</Editor>
}

function BranchField({ branches, id, setId, fixed }: {
  branches: Branch[]; id: string; setId: (id: string) => void; fixed: boolean
}) {
  return <label className="staff-field">Catalog branch<select value={id} disabled={fixed} onChange={event => setId(event.target.value)}>
    {branches.map(branch => <option key={branch.id} value={branch.id}>{branch.name}{branch.active ? '' : ' (inactive)'}</option>)}
  </select></label>
}

function ServiceForm({ service, data, busy, mutate }: { service?: Service; data: Workspace; busy: boolean; mutate: Mutate }) {
  const [branchId, setBranch] = useState(service?.branch_id ?? '')
  const branch = data.branches.find(item => item.id === branchId)?.id ?? data.branches[0]?.id ?? ''
  if (!data.branches.length) return <p>Create a branch before adding a service.</p>
  return <CatalogForm entity="service" entry={service} busy={busy} mutate={mutate}
    serialize={form => ({ branch_id: branch, prefix: field(form, 'prefix'), minutes: Number(form.get('minutes')),
      description: field(form, 'description'), accepting: form.has('accepting') })}
    fields={<>
      <BranchField branches={data.branches} id={branch} setId={setBranch} fixed={Boolean(service)} />
      <label className="staff-field">Token prefix<input name="prefix" pattern="[A-Z][A-Z0-9]{0,7}" required defaultValue={service?.prefix}
        title="One to eight uppercase letters or digits, starting with a letter" /></label>
      <label className="staff-field">Estimated service time (minutes)<input name="minutes" type="number" min={1} max={480}
        required defaultValue={service?.minutes ?? 8} /></label>
      <label className="staff-field">Service description<textarea name="description" maxLength={300} defaultValue={service?.description} /></label>
      <label className="staff-check"><input name="accepting" type="checkbox" defaultChecked={service?.accepting ?? true} /> Accept new tokens</label>
    </>} />
}

function CounterForm({ counter, data, busy, mutate }: { counter?: Counter; data: Workspace; busy: boolean; mutate: Mutate }) {
  const [branchId, setBranch] = useState(counter?.branch_id ?? '')
  const branch = data.branches.find(item => item.id === branchId)?.id ?? data.branches[0]?.id ?? ''
  if (!data.branches.length) return <p>Create a branch before adding a counter.</p>
  return <CatalogForm entity="counter" entry={counter} busy={busy} mutate={mutate}
    serialize={form => ({ branch_id: branch, service_ids: form.getAll('eligible') })}
    fields={<>
      <BranchField branches={data.branches} id={branch} setId={setBranch} fixed={Boolean(counter)} />
      <fieldset key={branch} className="staff-form"><legend>Eligible services</legend>
        {data.services.filter(service => service.branch_id === branch).map(service =>
          <label className="staff-check" key={service.id}><input name="eligible" type="checkbox" value={service.id}
            defaultChecked={counter?.service_ids.includes(service.id)} />{service.name}</label>)}
        {!data.services.some(service => service.branch_id === branch) && <p>No services in this branch.</p>}
      </fieldset>
    </>} />
}

function Members({ data, busy, profileId, mutate }: { data: Workspace; busy: boolean; profileId: string; mutate: Mutate }) {
  const change = (user: string, role: string, enabled: boolean) => mutate(api =>
    api('/members/' + user, 'PUT', { role, enabled }))
  return <section id="staff" className="staff-card">
    <div className="staff-heading"><UsersRound size={20} aria-hidden="true" /><h2>Organization members</h2></div>
    <p>Ask the person to sign in to QueueLess and share their profile UUID from their account page.</p>
    <form onSubmit={event => submit(event, form => change(field(form, 'profile'), field(form, 'role'), true))}>
      <fieldset className="staff-form" disabled={busy}>
        <label className="staff-field">Profile UUID<input name="profile" required pattern={uuid} autoComplete="off" /></label>
        <label className="staff-field">Membership role<select name="role"><option value="customer">Customer</option>
          <option value="operator">Operator</option></select></label>
        <button type="submit" className="button primary">Grant membership</button>
      </fieldset>
    </form>
    <ul className="staff-records">
      {data.members.map(member => <li key={member.user_id}>
        <code>{member.user_id}</code>
        <div className="staff-actions">
          {member.roles.map(role => <span key={role} className="staff-chip">{label(role)}
            {member.user_id !== profileId && role !== 'organization_admin' &&
              <button type="button" disabled={busy} onClick={() => {
                if (window.confirm(`Revoke this member’s ${role} access?`)) change(member.user_id, role, false)
              }}>Revoke</button>}
          </span>)}
        </div>
      </li>)}
    </ul>
  </section>
}

function Assignments({ data, busy, profileId, mutate }: { data: Workspace; busy: boolean; profileId: string; mutate: Mutate }) {
  const [branchId, setBranch] = useState('')
  const branches = data.branches.filter(branch => branch.active)
  const branch = branches.find(item => item.id === branchId) ?? branches[0]
  const operators = data.members.filter(member => member.user_id !== profileId && member.roles.includes('operator'))
  const counters = data.counters.filter(counter => counter.branch_id === branch?.id)
  function change(user: string, branch: string, counter: string, enabled: boolean) {
    mutate(api => api('/operators/' + user + '/assignments', 'PUT', { branch_id: branch, counter_id: counter, enabled }))
  }
  return <section className="staff-card">
    <h2>Counter assignments</h2>
    {operators.length > 0 && branch ? <form onSubmit={event => submit(event, form => {
      change(field(form, 'operator'), branch.id, field(form, 'counter'), true)
    })}>
      <fieldset className="staff-form" disabled={busy}>
        <label className="staff-field">Operator<select name="operator" required>
          {operators.map(operator => <option key={operator.user_id}>{operator.user_id}</option>)}</select></label>
        <label className="staff-field">Assignment branch<select value={branch.id} onChange={event => setBranch(event.target.value)}>
          {branches.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="staff-field">Assignment counter<select name="counter" required>
          {counters.map(counter => <option key={counter.id} value={counter.id}>{counter.name}</option>)}</select></label>
        <button className="button primary" type="submit" disabled={!counters.length}>Assign counter</button>
      </fieldset>
    </form> : <p>Configure an active branch, a counter and an operator membership to create an assignment.</p>}
    {!data.assignments.length && <p>No counter assignments yet.</p>}
    <ul className="staff-records">{data.assignments.map(item => <li key={item.user_id + item.counter_id}>
      <strong>{data.counters.find(counter => counter.id === item.counter_id)?.name}</strong>
      <span>{data.branches.find(branch => branch.id === item.branch_id)?.name}</span><code>{item.user_id}</code>
      {item.user_id !== profileId && <button className="button outline" disabled={busy} onClick={() => {
        if (window.confirm('Revoke this counter assignment?')) change(item.user_id, item.branch_id, item.counter_id, false)
      }}>Revoke assignment</button>}
    </li>)}</ul>
  </section>
}

function AdminSpace({ data, busy, mutate, profileId }: { data: Workspace; busy: boolean; mutate: Mutate; profileId: string }) {
  return <>
    <section className="staff-card staff-overview">
      <div className="staff-heading"><BarChart3 size={21} aria-hidden="true" /><h2>{data.name} overview</h2></div>
      <dl className="staff-metrics">
        {statuses.map(status => <div key={status}><dt>{label(status)}{['completed', 'cancelled', 'no_show'].includes(status) ? ' total' : ' now'}</dt>
          <dd>{data.tokens[status]}</dd></div>)}
        <div><dt>Operating counters</dt><dd>{data.operating_counters}</dd></div>
        <div><dt>Available counters</dt><dd>{data.available_counters}</dd></div>
      </dl>
      <h3><Building2 size={17} aria-hidden="true" /> Branch and service queues</h3>
      {data.branches.length ? <ul className="staff-records">{data.branches.map(branch => <li key={branch.id}>
        <strong>{branch.name}</strong><span>{branch.active ? 'Active' : 'Inactive'}</span>
        {data.services.filter(service => service.branch_id === branch.id).map(service => <span key={service.id}>
          {service.name} · {service.waiting} waiting · {branch.active && service.active && service.accepting ? 'Open' : 'Closed'}
        </span>)}
      </li>)}</ul> : <p>Create a branch to start configuring queues.</p>}
    </section>
    <div className="staff-grid">
      <BranchEditor data={data} busy={busy} mutate={mutate} />
      <Editor entity="service" entries={data.services}>{service =>
        <ServiceForm service={service} data={data} busy={busy} mutate={mutate} />
      }</Editor>
      <Editor entity="counter" entries={data.counters}>{counter =>
        <CounterForm counter={counter} data={data} busy={busy} mutate={mutate} />
      }</Editor>
      <Members data={data} busy={busy} mutate={mutate} profileId={profileId} />
      <Assignments data={data} busy={busy} mutate={mutate} profileId={profileId} />
    </div>
  </>
}

export function AdminDashboard() {
  return <StaffDashboard<Workspace> role="organization_admin">{(data, busy, mutate, profileId, scope) =>
    <AdminViews {...scope} data={data} busy={busy} mutate={mutate} profileId={profileId} />
  }</StaffDashboard>
}

function AdminViews({ organization, token, ...props }: Parameters<typeof AdminSpace>[0] & {
  organization: string; token: string
}) {
  const [showAnalytics, setShowAnalytics] = useState(false)
  return <>
    <nav className="workspace-menu" aria-label="Business management">
      <a href="#publication">Business settings</a><a href="#branch">Branches</a><a href="#service">Services</a>
      <a href="#counter">Counters</a><a href="#staff">Staff</a>
    </nav>
    <PublicationPanel key={organization + token} token={token} organization={organization} {...props} />
    <button className="button outline analytics-switch" type="button" aria-expanded={showAnalytics}
      onClick={() => setShowAnalytics(value => !value)}>{showAnalytics ? 'Hide analytics' : 'Open analytics'}</button>
    {showAnalytics && <Analytics organization={organization} token={token} />}
    <AdminSpace {...props} />
  </>
}

type Publication = {
  name: string; category: string; description: string
  published: boolean; enrollment_open: boolean; can_assign_self: boolean
}

function PublicationPanel({ token, organization, data, busy, mutate, profileId }: Parameters<typeof AdminSpace>[0] & {
  organization: string; token: string
}) {
  const { data: profile, error, retry } = useProductData<Publication>('/organizations/' + organization + '/publication', token)
  const [counterId, setCounterId] = useState('')
  const eligible = data.counters.filter(c => data.branches.some(b => b.id === c.branch_id && b.active) && c.service_ids.length)
  const counter = eligible.find(item => item.id === counterId) ?? eligible[0]
  const assigned = counter && data.assignments.some(item => item.user_id === profileId && item.counter_id === counter.id)
  if (!profile) return <section id="publication" className="staff-card">
    <h2>Business settings</h2>
    {error ? <><p>{error}</p><Link className="text-link" to="/business/setup">Activate a new business</Link></> : <p role="status">Loading business settings…</p>}
  </section>
  const configured = eligible.some(c => c.service_ids.some(id => data.services.some(s => s.id === id && s.active && s.accepting)))
  return <section id="publication" className="staff-card">
    <h2>Business settings</h2>
    <ol className="setup-steps" aria-label="Publication checklist">
      <li className="done">Business</li><li className={data.branches.some(b => b.active) ? 'done' : ''}><a href="#branch">Branch</a></li>
      <li className={data.services.some(s => s.active && s.accepting) ? 'done' : ''}><a href="#service">Services</a></li>
      <li className={configured ? 'done' : ''}><a href="#counter">Counters</a></li>
      <li className={profile.published ? 'done' : ''}>Published</li>
    </ol>
    <details><summary>Edit business information</summary>
      <form className="product-form" onSubmit={event => submit(event, form => mutate(async api => {
        await api('/business-profile', 'PUT', readBusiness(form))
        retry()
      }))}>
        <BusinessFields {...profile} /><button className="button outline" disabled={busy}>Save business information</button>
      </form>
    </details>
    {profile.can_assign_self && counter && <form onSubmit={event => submit(event, () => mutate(api =>
      api('/owner-assignment', 'PUT', { branch_id: counter.branch_id, counter_id: counter.id, enabled: !assigned })))}>
      <label className="staff-field">Your counter<select value={counter.id} onChange={event => setCounterId(event.target.value)}>
        {eligible.map(item => <option key={item.id} value={item.id}>{data.branches.find(b => b.id === item.branch_id)?.name} · {item.name}</option>)}
      </select></label>
      <button className="button outline" disabled={busy}>{assigned ? 'Remove my assignment' : 'Assign myself to this counter'}</button>
    </form>}
    <p>{profile.published ? 'Listed in business discovery.' : 'Draft. Visible only inside your organization.'}</p>
    {profile.published && <Link className="text-link" to={'/businesses/' + organization}>View public listing</Link>}
    {!configured && !profile.published ? <p>Add an active branch, an accepting service and an eligible counter before publishing.</p> :
      <form key={String(profile.published) + String(profile.enrollment_open)} onSubmit={event => submit(event, form => mutate(async api => {
        await api('/publication', 'PUT', { published: form.has('published'), enrollment_open: form.has('enrollment') })
        retry()
      }))}>
        <fieldset disabled={busy} className="staff-form">
          <label className="product-check"><input name="published" type="checkbox" defaultChecked={profile.published} /> List business publicly</label>
          <label className="product-check"><input name="enrollment" type="checkbox" defaultChecked={profile.enrollment_open} /> Accept public queue enrollment</label>
          <button className="button primary">Save publication settings</button>
        </fieldset>
      </form>}
  </section>
}

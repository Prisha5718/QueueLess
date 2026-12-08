import { useEffect, useState, type FormEvent } from 'react'
import { request } from './api'
import './analytics.css'

type Metrics = {
  issued: number; completed: number; cancelled: number; no_show: number; waiting: number; in_service: number; called: number
  wait_samples: number; wait_avg: number | null; wait_median: number | null; wait_p90: number | null; wait_max: number | null
  duration_samples: number; duration_avg: number | null; duration_median: number | null; workload_seconds: number | null
  observations: number; baseline_labels: number; prediction_labels: number
  baseline_mae: number | null; prediction_mae: number | null; paired_baseline_mae: number | null
}
type Bucket = Metrics & { key: string | null }
type Choice = { id: string; name: string; branch_id: string | null }
type ErrorMetrics = { mae_min: number; rmse_min: number }
type Report = {
  start: string; end: string; timezone: string; summary: Metrics
  arrivals: Bucket[]; hours: Bucket[]; weekdays: Bucket[]; services: Bucket[]; branches: Bucket[]; counters: Bucket[]; models: Bucket[]
  catalog: Record<'branches' | 'services' | 'counters', Choice[]>
  model: { version: string; algorithm: string; source: string; trained_at: string; counts: Record<string, number>; test: Record<string, ErrorMetrics> } | null
}

const initial = { days: '7', timezone: 'UTC', branch: '', service: '', counter: '', start: '', end: '' }
type Filters = typeof initial
const minutes = (value: number | null) => value === null ? 'Unavailable' : (value / 60).toFixed(1) + ' min'
const rate = (count: number, issued: number) => issued < 5 ? 'Unavailable (<5 tokens)' : (100 * count / issued).toFixed(1) + '%'
const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

function Series({ title, rows, label }: { title: string; rows: Bucket[]; label: (value: string) => string }) {
  const max = Math.max(1, ...rows.map(row => row.issued))
  return <section className="staff-card analytics-series">
    <h3>{title}</h3>
    {rows.length === 0 ? <p>No arrivals for these filters.</p> :
      <ol aria-label={title}>{rows.map(row => <li key={row.key}>
        <span>{label(row.key ?? '')}</span>
        <span className="analytics-bar" aria-hidden="true"><i style={{ width: (100 * row.issued / max) + '%' }} /></span>
        <strong>{row.issued}</strong>
      </li>)}</ol>}
    <p>Tokens issued · scale 0–{max}</p>
  </section>
}

function Breakdown({ title, rows, choices }: { title: string; rows: Bucket[]; choices: Choice[] }) {
  return <section className="staff-card analytics-breakdown">
    <h3>{title}</h3>
    {rows.length === 0 ? <p>No matching activity.</p> : <ul>{rows.map(row => <li key={row.key}>
      <strong>{choices.find(item => item.id === row.key)?.name ?? 'Historical catalog entry'}</strong>
      <dl>
        <div><dt>Issued</dt><dd>{row.issued}</dd></div>
        <div><dt>Completed</dt><dd>{row.completed}</dd></div>
        <div><dt>Cancelled</dt><dd>{row.cancelled}</dd></div>
        <div><dt>No-show</dt><dd>{row.no_show}</dd></div>
        <div><dt>Mean wait ({row.wait_samples})</dt><dd>{minutes(row.wait_avg)}</dd></div>
        <div><dt>Mean service ({row.duration_samples})</dt><dd>{minutes(row.duration_avg)}</dd></div>
        <div><dt>Observed workload</dt><dd>{minutes(row.workload_seconds)}</dd></div>
      </dl>
    </li>)}</ul>}
  </section>
}

function Results({ report }: { report: Report }) {
  const s = report.summary
  const busiest = report.services[0]
  const busiestName = report.catalog.services.find(item => item.id === busiest?.key)?.name
  const hour = report.hours[0]
  const model = report.model
  return <>
    <p>{report.start} through {report.end} · {report.timezone} · grouped by arrival date</p>
    {s.issued === 0 && <p>No tokens were issued in this period for these filters.</p>}
    <dl className="staff-metrics">
      <div><dt>Tokens issued</dt><dd>{s.issued}</dd></div>
      <div><dt>Customers served</dt><dd>{s.completed}</dd></div>
      <div><dt>Waiting now in cohort</dt><dd>{s.waiting}</dd></div>
      <div><dt>In service now in cohort</dt><dd>{s.in_service}</dd></div>
      <div><dt>Mean actual wait</dt><dd>{minutes(s.wait_avg)}</dd></div>
      <div><dt>Median actual wait</dt><dd>{minutes(s.wait_median)}</dd></div>
      <div><dt>P90 actual wait</dt><dd>{minutes(s.wait_p90)}</dd></div>
      <div><dt>Maximum actual wait</dt><dd>{minutes(s.wait_max)}</dd></div>
      <div><dt>Mean service time</dt><dd>{minutes(s.duration_avg)}</dd></div>
      <div><dt>Median service time</dt><dd>{minutes(s.duration_median)}</dd></div>
      <div><dt>Completion rate ({s.completed})</dt><dd>{rate(s.completed, s.issued)}</dd></div>
      <div><dt>Cancellation rate ({s.cancelled})</dt><dd>{rate(s.cancelled, s.issued)}</dd></div>
      <div><dt>No-show rate ({s.no_show})</dt><dd>{rate(s.no_show, s.issued)}</dd></div>
    </dl>
    <p>{s.wait_samples} first-call waits · {s.duration_samples} completed service durations. Rates use issued tokens as the denominator.</p>
    {s.issued >= 5 && <div className="analytics-insights">
      <h3>Activity highlights</h3>
      {busiestName && <p>{busiestName} recorded the most arrivals ({busiest.issued}).</p>}
      {hour && <p>The busiest hour began at {hour.key?.padStart(2, '0')}:00 ({hour.issued} arrivals in {report.timezone}).</p>}
    </div>}
    <div className="analytics-grid">
      <Series title="Arrival trend by day" rows={report.arrivals} label={value => value} />
      <Series title="Peak hours" rows={[...report.hours].sort((a, b) => Number(a.key) - Number(b.key))}
        label={value => value.padStart(2, '0') + ':00'} />
      <Series title="Day of week" rows={[...report.weekdays].sort((a, b) => Number(a.key) - Number(b.key))}
        label={value => weekdays[Number(value) - 1]} />
      <Breakdown title="Service performance" rows={report.services} choices={report.catalog.services} />
      <Breakdown title="Branch performance" rows={report.branches} choices={report.catalog.branches} />
      <Breakdown title="Counter workload" rows={report.counters} choices={report.catalog.counters} />
    </div>
    <section className="staff-card analytics-model">
      <h3>Prediction evaluation</h3>
      <p>{model ? 'Synthetic demonstration available for supported prospective waits.' : 'Baseline mode. No approved model is active for this organization.'}</p>
      {model && <>
        <p>System evaluation on {model.source} data · {model.version} · {model.trained_at.slice(0, 10)}</p>
        <p>{model.counts.train} training · {model.counts.validation} validation · {model.counts.test} test samples</p>
        <ul>{Object.entries(model.test).map(([name, error]) =>
          <li key={name}>{name} · MAE {error.mae_min.toFixed(2)} min · RMSE {error.rmse_min.toFixed(2)} min</li>)}</ul>
      </>}
      <h4>Observed prediction outcomes for this period</h4>
      <p>{s.observations} recorded predictions · {s.baseline_labels} labeled baseline and {s.prediction_labels} labeled ML estimates.</p>
      <p>Baseline MAE {minutes(s.baseline_mae)} · ML MAE {minutes(s.prediction_mae)} · Baseline MAE on the same ML cases {minutes(s.paired_baseline_mae)}.</p>
      {report.models.filter(row => row.key).map(row =>
        <p key={row.key}>{row.key} · {row.prediction_labels} labeled predictions · MAE {minutes(row.prediction_mae)}</p>)}
    </section>
  </>
}

export function Analytics({ organization, token }: { organization: string; token: string }) {
  const [filters, setFilters] = useState<Filters>(initial)
  const [applied, setApplied] = useState<Filters>(initial)
  const [report, setReport] = useState<Report | null>(null)
  const [catalog, setCatalog] = useState<Report['catalog']>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    const controller = new AbortController()
    const query = new URLSearchParams()
    for (const [key, value] of Object.entries(applied)) if (value) query.set(key, value)
    setReport(null)
    setBusy(true)
    setError('')
    void request<Report>('/organizations/' + encodeURIComponent(organization) + '/analytics?' + query, {
      signal: controller.signal, headers: { Authorization: 'Bearer ' + token }, cache: 'no-store',
    }).then(result => {
      if (!controller.signal.aborted) {
        setReport(result)
        setCatalog(result.catalog)
      }
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) {
        setError(failure instanceof Error ? failure.message : 'Could not load analytics.')
      }
    }).finally(() => {
      if (!controller.signal.aborted) setBusy(false)
    })
    return () => controller.abort()
  }, [organization, token, applied])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setApplied({ ...filters })
  }

  return <section className="analytics" aria-labelledby="analytics-title">
    <h2 id="analytics-title">Queue performance</h2>
    <form className="analytics-filters" onSubmit={submit}>
      <label className="staff-field">Date range<select value={filters.days} onChange={event =>
        setFilters({ ...filters, days: event.target.value, start: '', end: '' })}>
        <option value="1">Today</option><option value="7">Last 7 days</option>
        <option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="">Custom</option>
      </select></label>
      {!filters.days && <>
        <label className="staff-field">Start date<input type="date" required value={filters.start}
          onChange={event => setFilters({ ...filters, start: event.target.value })} /></label>
        <label className="staff-field">End date<input type="date" required value={filters.end} min={filters.start}
          onChange={event => setFilters({ ...filters, end: event.target.value })} /></label>
      </>}
      <label className="staff-field">Reporting timezone<select value={filters.timezone}
        onChange={event => setFilters({ ...filters, timezone: event.target.value })}>
        {['UTC', 'Asia/Kolkata', 'America/New_York', 'Europe/London'].map(zone => <option key={zone}>{zone}</option>)}
      </select></label>
      {(['branch', 'service', 'counter'] as const).map(key => <label className="staff-field" key={key}>
        {key[0].toUpperCase() + key.slice(1)} filter
        <select value={filters[key]} onChange={event => setFilters(key === 'branch'
          ? { ...filters, branch: event.target.value, service: '', counter: '' } : { ...filters, [key]: event.target.value })}>
          <option value="">All {key === 'branch' ? 'branches' : key + 's'}</option>
          {catalog?.[key === 'branch' ? 'branches' : key === 'service' ? 'services' : 'counters']
            .filter(item => key === 'branch' || !filters.branch || item.branch_id === filters.branch)
            .map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>)}
      <button className="button primary" type="submit" disabled={busy}>Apply filters</button>
    </form>
    {busy && <p role="status">Loading analytics…</p>}
    {error && <p role="alert" className="staff-error">{error}</p>}
    {report && <Results report={report} />}
  </section>
}

import React, { useState, useEffect, useCallback, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity,
  Truck,
  RefreshCw,
  ShieldCheck,
  Search,
  MessageCircle,
  Clock,
  ChevronRight,
  ChevronLeft,
  AlertTriangle,
  Send,
  UserCheck,
  CheckCircle2,
  X,
  Calculator,
  BarChart3,
  KeyRound,
  RotateCcw,
  Ban,
} from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import './style.css'
const RUPEE = '\u20B9'
const DOT = '\u00B7'
const DASH = '\u2014'
const ELLIPSIS = '\u2026'
const primaryBtn =
  'inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 font-semibold text-sm bg-gradient-to-r from-sky-600 to-teal-600 text-white shadow-sm hover:from-sky-700 hover:to-teal-700 disabled:opacity-50 transition'
const secondaryBtn =
  'inline-flex items-center justify-center gap-2 rounded-xl px-3.5 py-2 font-semibold text-sm bg-white text-slate-700 border border-slate-300 shadow-xs hover:bg-slate-50 hover:border-slate-400 disabled:opacity-50 transition'
const amberBtn =
  'inline-flex items-center justify-center gap-2 rounded-xl px-3.5 py-2 font-semibold text-sm bg-amber-600 text-white shadow-sm hover:bg-amber-700 disabled:opacity-50 transition'
const panel =
  'rounded-2xl border border-slate-200/90 bg-white/95 backdrop-blur-xs p-5 md:p-6 shadow-sm'
const pretty = x => (x == null ? 'Not measured' : String(x))
const time = x => (x ? new Date(x).toLocaleString() : DASH)
const formatErrorDetail = data => {
  if (typeof data?.detail === 'string') return data.detail
  if (data?.detail && typeof data.detail === 'object' && !Array.isArray(data.detail)) {
    return data.detail.message || JSON.stringify(data.detail)
  }
  if (Array.isArray(data?.detail)) {
    return data.detail.map(item => item?.msg || JSON.stringify(item)).join('; ')
  }
  return null
}
const stateBadge = state => {
  const s = String(state || '').toLowerCase()
  if (s === 'resolved') return 'bg-emerald-50 text-emerald-700 ring-emerald-200'
  if (s === 'escalated') return 'bg-rose-50 text-rose-700 ring-rose-200'
  if (s === 'open') return 'bg-sky-50 text-sky-700 ring-sky-200'
  return 'bg-slate-100 text-slate-700 ring-slate-200'
}
const jobBadge = state => {
  const s = String(state || '').toLowerCase()
  if (['done', 'completed', 'sent', 'succeeded'].includes(s)) {
    return 'bg-emerald-50 text-emerald-700 ring-emerald-200'
  }
  if (['failed', 'cancelled', 'canceled', 'overdue'].includes(s)) {
    return 'bg-rose-50 text-rose-700 ring-rose-200'
  }
  return 'bg-amber-50 text-amber-800 ring-amber-200'
}
const blankFilters = {
  search: '',
  state: '',
  brand: '',
  reason_code: '',
  language: '',
  opted_out: '',
  human_takeover: '',
}
const DEFAULT_SCENARIO = {
  volume: 0,
  targetRate: 30,
  outreachCost: 5,
  savedPerRescue: 150,
}
const getNextValidIstDate = () => {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date())
  const get = t => Number(parts.find(p => p.type === t).value)
  const d = new Date(Date.UTC(get('year'), get('month') - 1, get('day') + 1))
  if (d.getUTCDay() === 0) d.setUTCDate(d.getUTCDate() + 1)
  return d.toISOString().slice(0, 10)
}
const QUICK_REPLIES = [
  { label: 'Incomplete addr', text: 'Send to MG Road' },
  { label: 'Full addr', text: 'House 42B, Indiranagar, Near Metro Gate 2, Bengaluru 560038' },
  { label: 'Valid reschedule', text: getNextValidIstDate() + ' morning' },
  { label: 'Sunday slot', text: 'Please deliver on Sunday' },
  { label: 'Hinglish', text: 'Kal shaam 5 baje ke baad deliver kar dena' },
  { label: 'Confirm', text: 'confirm' },
  { label: 'STOP opt-out', text: 'STOP' },
]
function App() {
  const [token, setToken] = useState('')
  const [filters, setFilters] = useState(blankFilters)
  const [cases, setCases] = useState([])
  const [metrics, setMetrics] = useState(null)
  const [jobs, setJobs] = useState([])
  const [offset, setOffset] = useState(0)
  const [detail, setDetail] = useState(null)
  const [reply, setReply] = useState('')
  const [busy, setBusy] = useState(false)
  const [busyLabel, setBusyLabel] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [caseError, setCaseError] = useState('')
  const [caseNotice, setCaseNotice] = useState('')
  const [simulatorSeeded, setSimulatorSeeded] = useState(false)
  const [scenario, setScenario] = useState(DEFAULT_SCENARIO)
  const detailRef = useRef(null)
  const chatBoxRef = useRef(null)
  const limit = 50
  useEffect(() => {
    if (!metrics || simulatorSeeded) return
    const nextVolume = metrics.shipment_count ?? metrics.case_count ?? 0
    setScenario(current => ({
      ...current,
      volume: nextVolume,
    }))
    if (nextVolume > 0) setSimulatorSeeded(true)
  }, [metrics, simulatorSeeded])
  useEffect(() => {
    const box = chatBoxRef.current
    if (box) box.scrollTop = box.scrollHeight
  }, [detail?.case?.ndr_id, detail?.conversation?.length])
  const liveVolume = metrics ? (metrics.shipment_count ?? metrics.case_count ?? 0) : 0
  const volumeNum = Math.max(0, Number(scenario.volume) || 0)
  const targetRateNum = Math.max(0, Number(scenario.targetRate) || 0)
  const outreachCostNum = Math.max(0, Number(scenario.outreachCost) || 0)
  const savedPerRescueNum = Math.max(0, Number(scenario.savedPerRescue) || 0)
  const rescuedShipments = Math.round((volumeNum * targetRateNum) / 100)
  const totalOutreachCost = volumeNum * outreachCostNum
  const grossRtoSaved = rescuedShipments * savedPerRescueNum
  const netMonthlySavings = grossRtoSaved - totalOutreachCost
  const hasRescued = rescuedShipments > 0
  const projectedCostPerRescue = hasRescued ? totalOutreachCost / rescuedShipments : null
  const meetsTarget = hasRescued && projectedCostPerRescue < 10
  const api = useCallback(
    async (path, method = 'GET', payload) => {
      const response = await fetch(path, {
        method,
        headers: {
          Authorization: 'Bearer ' + token,
          ...(payload !== undefined ? { 'Content-Type': 'application/json' } : {}),
        },
        ...(payload !== undefined ? { body: JSON.stringify(payload) } : {}),
      })
      let data
      try {
        data = await response.json()
      } catch {
        data = {}
      }
      if (!response.ok) {
        throw Error(formatErrorDetail(data) || 'Request failed (' + response.status + ')')
      }
      return data
    },
    [token]
  )
  const run = async (task, { label = 'Working' + ELLIPSIS, local = false } = {}) => {
    setBusy(true)
    setBusyLabel(label)
    setError('')
    setNotice('')
    if (local) {
      setCaseError('')
      setCaseNotice('')
    }
    try {
      await task()
    } catch (e) {
      const msg = e?.message || 'Unexpected error'
      setError(msg)
      if (local) setCaseError(msg)
    } finally {
      setBusy(false)
      setBusyLabel('')
    }
  }
  const load = async (page = offset, currentFilters = filters) => {
    const q = new URLSearchParams({ limit, offset: page })
    Object.entries(currentFilters).forEach(([k, v]) => {
      if (v !== '') q.set(k, v)
    })
    const [c, m, j] = await Promise.all([
      api('/api/cases?' + q),
      api('/api/metrics'),
      api('/api/jobs'),
    ])
    setCases(Array.isArray(c) ? c : [])
    setMetrics(m)
    setJobs(Array.isArray(j) ? j : [])
    setOffset(page)
  }
  const select = async (id, shouldScroll = false) => {
    const data = await api('/api/cases/' + encodeURIComponent(id))
    setDetail(data)
    if (shouldScroll) {
      setCaseError('')
      setCaseNotice('')
      setTimeout(() => {
        detailRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 60)
    }
  }
  const mutate = async (suffix, payload, label) => {
    if (!detail?.case?.ndr_id) return false
    const ndrId = detail.case.ndr_id
    const path = '/api/cases/' + encodeURIComponent(ndrId) + suffix
    let ok = false
    await run(
      async () => {
        const result = await api(path, 'POST', payload)
        await select(ndrId, false)
        await load()
        const rawOutcome = result?.outcome || result?.status || 'updated'
        const outcomeText = String(rawOutcome).replaceAll('_', ' ')
        const msg = label ? label + ': ' + outcomeText : outcomeText
        setCaseNotice(msg)
        setNotice(msg)
        ok = true
      },
      { label: (label || 'Updating') + ELLIPSIS, local: true }
    )
    return ok
  }
  const handleSendReply = async e => {
    if (e) e.preventDefault()
    const text = reply.trim()
    if (!text || busy) return
    const ok = await mutate('/simulate-turn', { text }, 'Customer turn')
    if (ok) setReply('')
  }
  const kpis = metrics
    ? [
        ['Shipments', metrics.shipment_count ?? metrics.case_count, Truck, 'bg-sky-100 text-sky-700'],
        ['Contacted ' + DOT + ' simulated', metrics.contacted_shipments, MessageCircle, 'bg-indigo-100 text-indigo-700'],
        ['Resolved shipments', metrics.resolved_shipments, ShieldCheck, 'bg-emerald-100 text-emerald-700'],
        ['Escalated cases', metrics.escalated, AlertTriangle, 'bg-rose-100 text-rose-700'],
        [
          'Median resolution',
          metrics.median_resolution_minutes == null ? null : metrics.median_resolution_minutes + ' min',
          Clock,
          'bg-amber-100 text-amber-700',
        ],
        ['Verified post-action deliveries', metrics.rescued, CheckCircle2, 'bg-teal-100 text-teal-700'],
        [
          'Rescue rate ' + DOT + ' lower bound',
          metrics.rescued_percentage == null ? null : metrics.rescued_percentage + '%',
          Activity,
          'bg-sky-100 text-sky-700',
        ],
        [
          'Cost per rescued shipment',
          metrics.cost_per_rescued_shipment_inr == null ? null : RUPEE + metrics.cost_per_rescued_shipment_inr,
          Calculator,
          'bg-emerald-100 text-emerald-700',
        ],
        [
          'Outcome checks',
          metrics.rescue_checked_shipments == null
            ? null
            : metrics.rescue_checked_shipments + '/' + metrics.rescue_eligible_shipments,
          BarChart3,
          'bg-slate-200 text-slate-700',
        ],
      ]
    : []
  const chart = metrics
    ? [
        { name: 'Open', count: metrics.open, fill: '#0284c7' },
        { name: 'Resolved', count: metrics.resolved, fill: '#059669' },
        { name: 'Escalated', count: metrics.escalated, fill: '#e11d48' },
      ]
    : []
  const rootCause = metrics?.root_cause_intelligence || []
  const conversation = detail?.conversation || []
  const timeline = detail?.shipment_observation?.timeline || []
  const audit = detail?.audit || []
  const current = detail?.case
  const hasFilters = Object.values(filters).some(value => value !== '')
  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-gradient-to-r from-slate-950 via-slate-900 to-sky-950 text-white border-b border-white/10 shadow-md">
        <div className="max-w-[1500px] mx-auto px-5 md:px-8 py-4 flex justify-between items-center flex-wrap gap-3">
          <div className="flex items-center gap-3.5">
            <div className="bg-gradient-to-br from-sky-500 to-teal-500 rounded-2xl p-2.5 shadow-md ring-1 ring-white/20">
              <Truck size={23} />
            </div>
            <div>
              <h1 className="font-bold text-xl tracking-tight">Dellivery NDR Rescue</h1>
              <p className="text-sky-200/90 text-xs md:text-sm">
                Operations console {DOT} Deterministic guardrails &amp; pilot telemetry
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {metrics && (
              <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-white/10 border border-white/15 px-3 py-1 text-xs font-medium text-sky-100 tabular-nums">
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
                {liveVolume.toLocaleString('en-IN')} shipments loaded
              </span>
            )}
            <a
              className="rounded-xl bg-white/10 hover:bg-white/20 border border-white/15 px-3 py-1.5 text-xs md:text-sm font-medium text-white transition"
              href="/ui/"
            >
              Operations console
            </a>
          </div>
        </div>
      </header>
      <main className="max-w-[1500px] w-full mx-auto p-4 md:p-7 space-y-5 flex-1">
        <section className={panel}>
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={e => {
              e.preventDefault()
              run(() => load(0), { label: 'Loading dashboard' + ELLIPSIS })
            }}
          >
            <label className="text-xs font-semibold uppercase tracking-wide text-slate-600 flex flex-col gap-1.5 flex-1 min-w-[240px] max-w-md">
              <span className="inline-flex items-center gap-1.5">
                <KeyRound size={13} className="text-sky-600" /> Operator token
              </span>
              <input
                type="password"
                autoComplete="off"
                placeholder="Paste OPS_API_TOKEN from .env"
                value={token}
                onChange={e => setToken(e.target.value)}
                required
              />
            </label>
            <button className={primaryBtn} disabled={busy || !token} type="submit">
              <RefreshCw size={16} className={busy ? 'animate-spin' : ''} /> Refresh
            </button>
            <button
              type="button"
              className={secondaryBtn}
              disabled={busy || !token}
              onClick={() =>
                run(
                  async () => {
                    const r = await api('/api/sync', 'POST')
                    await load(0)
                    setNotice('Imported ' + (r?.created ?? 0) + ' new cases from TMS')
                  },
                  { label: 'Syncing TMS' + ELLIPSIS }
                )
              }
            >
              <Truck size={16} /> Sync TMS
            </button>
            {metrics?.source_mode && (
              <span className="text-xs font-medium text-slate-600" role="status">
                Sync source: {metrics.source_mode === 'mock' ? 'mock demo data' : 'live TMS'}
              </span>
            )}
          </form>
          {error && (
            <div
              className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 flex items-center gap-2"
              role="alert"
            >
              <AlertTriangle size={16} className="shrink-0" />
              <span>{error}</span>
            </div>
          )}
          {notice && (
            <div
              className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800 flex items-center gap-2"
              role="status"
            >
              <CheckCircle2 size={16} className="shrink-0" />
              <span>{notice}</span>
            </div>
          )}
          {busy && (
            <p className="mt-2.5 text-xs font-medium text-sky-700" role="status">
              {busyLabel || 'Working' + ELLIPSIS}
            </p>
          )}
        </section>
        {metrics && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-3 gap-3.5">
              {kpis.map(([label, value, Icon, tone]) => (
                <section
                  key={label}
                  className={panel + ' flex items-start gap-3.5 hover:border-sky-200 hover:shadow-md transition'}
                >
                  <div className={'rounded-xl p-2.5 shrink-0 ' + tone}>
                    <Icon size={20} />
                  </div>
                  <div className="min-w-0">
                    <p className="text-xl md:text-2xl font-bold text-slate-900 tabular-nums leading-tight truncate">
                      {pretty(value)}
                    </p>
                    <p className="text-slate-500 text-xs mt-1">{label}</p>
                  </div>
                </section>
              ))}
            </div>
            {metrics.targets && (
              <section className={panel}>
                <h2 className="font-semibold text-slate-900 mb-1">4-week pilot targets</h2>
                <p className="text-xs text-slate-500 mb-3">Client brief targets shown beside live evidence; no live baseline is fabricated.</p>
                <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
                  {[
                    ['RTO baseline', metrics.targets.rto_rate_baseline_pct + '%'],
                    ['RTO target', '< ' + metrics.targets.rto_rate_target_pct + '%'],
                    ['Re-attempt success', '> ' + metrics.targets.reattempt_success_target_pct + '%'],
                    ['Median resolution', '< ' + metrics.targets.median_resolution_target_hours + ' hrs'],
                    ['Cost per rescued', '< ' + RUPEE + metrics.targets.cost_per_rescued_target_inr],
                  ].map(([label, value]) => (
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3" key={label}>
                      <p className="font-bold text-lg text-slate-900">{value}</p>
                      <p className="text-xs text-slate-500 mt-0.5">{label}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}
            <div className="grid lg:grid-cols-2 gap-4">
              <section className={panel}>
                <h2 className="font-semibold text-slate-900 mb-1">Case status</h2>
                <p className="text-xs text-slate-500 mb-4">Current distribution across stored cases.</p>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chart}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fill: '#475569', fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 12 }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '0.75rem',
                          borderColor: '#cbd5e1',
                          boxShadow: '0 8px 24px rgba(15,23,42,0.08)',
                        }}
                      />
                      <Bar dataKey="count" radius={[8, 8, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
              <section className={panel}>
                <h2 className="font-semibold text-slate-900 mb-1">Outreach SLA &amp; evidence</h2>
                <p className="text-xs text-slate-500 mb-4">
                  Tracks first-outreach timeliness and pending job queue health.
                </p>
                <div className="grid grid-cols-2 gap-3">
                  {[
                    ['On time', metrics.outreach_sla_on_time, 'bg-emerald-50/80 border-emerald-200/80 text-emerald-900'],
                    ['Late', metrics.outreach_sla_late, 'bg-rose-50/80 border-rose-200/80 text-rose-900'],
                    ['Unknown deadline', metrics.outreach_sla_unknown, 'bg-slate-50 border-slate-200 text-slate-800'],
                    ['Overdue jobs', metrics.overdue_jobs, 'bg-amber-50/80 border-amber-200/80 text-amber-900'],
                  ].map(([k, v, cls]) => (
                    <div className={'rounded-xl border p-3.5 ' + cls} key={k}>
                      <p className="font-bold text-2xl tabular-nums">{pretty(v)}</p>
                      <p className="text-xs opacity-80 mt-0.5">{k}</p>
                    </div>
                  ))}
                </div>
                {metrics.note && <p className="text-xs text-slate-500 mt-3.5 leading-relaxed">{metrics.note}</p>}
              </section>
            </div>
          </>
        )}
        {metrics && (
          <section className={panel}>
            <h2 className="font-semibold text-slate-900 mb-1">Root-Cause Intelligence</h2>
            <p className="text-xs text-slate-500 mb-4">
              Deterministic aggregation from stored cases, not ML or a fabricated prediction.
            </p>
            {rootCause.length ? (
              <div className="space-y-5">
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      layout="vertical"
                      data={rootCause.slice(0, 8)}
                      margin={{ left: 8, right: 20, top: 4, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e2e8f0" />
                      <XAxis type="number" allowDecimals={false} tick={{ fill: '#64748b', fontSize: 12 }} />
                      <YAxis
                        type="category"
                        dataKey="reason_code"
                        width={220}
                        tick={{ fontSize: 11, fill: '#334155' }}
                        interval={0}
                      />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '0.75rem',
                          borderColor: '#cbd5e1',
                          boxShadow: '0 8px 24px rgba(15,23,42,0.08)',
                        }}
                      />
                      <Bar dataKey="total" fill="#0284c7" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="min-w-[1050px] w-full text-sm text-left">
                    <thead className="bg-slate-50 text-slate-600 text-xs uppercase tracking-wide">
                      <tr>
                        {['Reason', 'Cases', 'Share', 'Escalated', 'Opted out', 'Takeover', 'Scheduled', 'Rescued', 'Action'].map(
                          x => (
                            <th
                              className={
                                'p-3 whitespace-nowrap ' +
                                (x === 'Reason'
                                  ? 'sticky left-0 bg-slate-50 z-10'
                                  : ['Action'].includes(x)
                                    ? ''
                                    : 'text-right')
                              }
                              key={x}
                            >
                              {x}
                            </th>
                          )
                        )}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {rootCause.map(row => (
                        <tr className="hover:bg-sky-50/60 transition" key={row.reason_code}>
                          <td className="p-3 font-medium text-slate-900 whitespace-nowrap sticky left-0 bg-white z-10">
                            {row.reason_code}
                          </td>
                          <td className="p-3 text-right tabular-nums">{row.total}</td>
                          <td className="p-3 text-right tabular-nums">{row.share_pct}%</td>
                          {['escalated', 'opted_out', 'human_takeover', 'scheduled', 'rescued'].map(k => (
                            <td className="p-3 text-right tabular-nums" key={k}>
                              {row.outcomes?.[k] ?? 0}
                            </td>
                          ))}
                          <td className="p-3 min-w-56 text-slate-600">{row.recommended_action}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">No stored cases available for root-cause aggregation.</p>
            )}
          </section>
        )}
        {metrics && (
          <section className={panel}>
            <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
              <div>
                <h2 className="font-semibold text-slate-900 mb-1 flex items-center gap-2">
                  <Calculator size={18} className="text-teal-600" /> Business Impact Simulator
                </h2>
                <p className="text-xs text-slate-500">
                  Modeled scenario estimates seeded from live shipment count ({liveVolume.toLocaleString('en-IN')}), not
                  realized revenue or RTO savings.
                </p>
              </div>
              {volumeNum !== liveVolume && (
                <button
                  type="button"
                  className={secondaryBtn + ' text-xs py-1.5'}
                  onClick={() => setScenario(current => ({ ...current, volume: liveVolume }))}
                >
                  <RotateCcw size={14} /> Reset to live ({liveVolume.toLocaleString('en-IN')})
                </button>
              )}
            </div>
            <div className="grid md:grid-cols-4 gap-4">
              {[
                ['volume', 'Monthly NDR volume', 0, 1000000],
                ['targetRate', 'Target rescue rate (%)', 0, 100],
                ['outreachCost', 'Outreach cost per case (' + RUPEE + ')', 0, 10000],
                ['savedPerRescue', 'RTO/re-attempt saved per rescue (' + RUPEE + ')', 0, 10000],
              ].map(([key, label, min, max]) => (
                <label className="text-xs font-medium text-slate-600 flex flex-col gap-1.5" key={key}>
                  {label}
                  <input
                    className="tabular-nums text-sm"
                    type="number"
                    min={min}
                    max={max}
                    step="any"
                    value={scenario[key]}
                    onChange={e => setScenario({ ...scenario, [key]: e.target.value })}
                  />
                </label>
              ))}
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 mt-5">
              {[
                [
                  'Estimated rescued shipments',
                  rescuedShipments.toLocaleString('en-IN'),
                  'bg-slate-50 border-slate-200 text-slate-900',
                ],
                [
                  'Total outreach cost',
                  RUPEE + totalOutreachCost.toLocaleString('en-IN'),
                  'bg-slate-50 border-slate-200 text-slate-900',
                ],
                [
                  'Gross RTO cost saved',
                  RUPEE + grossRtoSaved.toLocaleString('en-IN'),
                  'bg-sky-50/70 border-sky-200 text-sky-950',
                ],
                [
                  'Net monthly savings',
                  RUPEE + netMonthlySavings.toLocaleString('en-IN'),
                  netMonthlySavings >= 0
                    ? 'bg-emerald-50/80 border-emerald-200 text-emerald-950'
                    : 'bg-rose-50/80 border-rose-200 text-rose-950',
                ],
                [
                  'Projected cost per rescued',
                  hasRescued ? RUPEE + projectedCostPerRescue.toFixed(2) : DASH,
                  !hasRescued
                    ? 'bg-slate-50 border-slate-200 text-slate-600'
                    : meetsTarget
                      ? 'bg-emerald-50/80 border-emerald-200 text-emerald-900'
                      : 'bg-amber-50/80 border-amber-200 text-amber-900',
                ],
              ].map(([label, value, cls]) => (
                <div className={'rounded-xl border p-3.5 ' + cls} key={label}>
                  <p className="font-bold text-lg tabular-nums">{value}</p>
                  <p className="text-xs opacity-75 mt-0.5">{label}</p>
                </div>
              ))}
            </div>
            <p
              className={
                'text-sm font-semibold mt-3.5 inline-flex items-center gap-2 rounded-lg px-3 py-1.5 ' +
                (!hasRescued
                  ? 'bg-slate-100 text-slate-600'
                  : meetsTarget
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-amber-50 text-amber-800')
              }
            >
              {!hasRescued
                ? 'Enter a positive volume and target rescue rate to evaluate the < ' + RUPEE + '10 target.'
                : meetsTarget
                  ? 'Projected cost meets the < ' + RUPEE + '10 target.'
                  : 'Projected cost exceeds the < ' + RUPEE + '10 target.'}
            </p>
          </section>
        )}
        <section className={panel}>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <h2 className="font-semibold text-slate-900 flex items-center gap-2">
              <Search size={18} className="text-sky-600" /> Shipment queue
            </h2>
            {hasFilters && (
              <button
                type="button"
                className="text-xs font-semibold text-sky-700 hover:underline inline-flex items-center gap-1"
                onClick={() => {
                  setFilters(blankFilters)
                  if (token) run(() => load(0, blankFilters), { label: 'Clearing filters' + ELLIPSIS })
                }}
              >
                <RotateCcw size={13} /> Clear filters
              </button>
            )}
          </div>
          <form
            className="flex flex-wrap items-end gap-2.5"
            onSubmit={e => {
              e.preventDefault()
              run(() => load(0), { label: 'Applying filters' + ELLIPSIS })
            }}
          >
            {['search', 'brand', 'reason_code'].map(k => (
              <label className="text-xs font-medium text-slate-600 flex flex-col gap-1" key={k}>
                {{ search: 'NDR / AWB', brand: 'Brand', reason_code: 'Reason' }[k]}
                <input
                  className="w-40 text-sm"
                  value={filters[k]}
                  onChange={e => setFilters({ ...filters, [k]: e.target.value })}
                />
              </label>
            ))}
            {Object.entries({
              state: ['open', 'resolved', 'escalated'],
              language: ['en', 'hi', 'hinglish', 'ta'],
              opted_out: ['true', 'false'],
              human_takeover: ['true', 'false'],
            }).map(([k, options]) => (
              <label key={k} className="text-xs font-medium text-slate-600 flex flex-col gap-1 capitalize">
                {k.replaceAll('_', ' ')}
                <select
                  className="text-sm"
                  value={filters[k]}
                  onChange={e => setFilters({ ...filters, [k]: e.target.value })}
                >
                  <option value="">All</option>
                  {options.map(x => (
                    <option key={x} value={x}>
                      {x}
                    </option>
                  ))}
                </select>
              </label>
            ))}
            <button className={primaryBtn} disabled={!token || busy} type="submit">
              Apply
            </button>
          </form>
          <div className="overflow-x-auto mt-4 rounded-xl border border-slate-200">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-slate-600 text-xs uppercase tracking-wide">
                <tr>
                  {['NDR', 'AWB', 'Brand', 'Reason', 'Language', 'State', 'STOP', 'Takeover', ''].map((x, i) => (
                    <th key={i} className="p-3 whitespace-nowrap">
                      {x}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {cases.map(c => {
                  const selected = current?.ndr_id === c.ndr_id
                  return (
                    <tr
                      key={c.ndr_id}
                      className={
                        'transition ' +
                        (selected ? 'bg-sky-50 ring-1 ring-inset ring-sky-200' : 'hover:bg-slate-50')
                      }
                    >
                      <td className="p-3 font-medium text-slate-900 whitespace-nowrap">{c.ndr_id ?? DASH}</td>
                      <td className="p-3 font-mono text-xs text-slate-700 whitespace-nowrap">{c.awb ?? DASH}</td>
                      <td className="p-3 whitespace-nowrap">{c.brand ?? DASH}</td>
                      <td className="p-3">{c.reason_code ?? DASH}</td>
                      <td className="p-3">
                        <span className="inline-flex rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700 ring-1 ring-inset ring-indigo-200">
                          {c.language ?? DASH}
                        </span>
                      </td>
                      <td className="p-3">
                        <span
                          className={
                            'inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset capitalize ' +
                            stateBadge(c.state)
                          }
                        >
                          {c.state ?? DASH}
                        </span>
                      </td>
                      <td className="p-3">
                        <span
                          className={
                            'inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ' +
                            (c.opted_out ? 'bg-rose-100 text-rose-700' : 'bg-slate-100 text-slate-500')
                          }
                        >
                          {c.opted_out ? 'Yes' : 'No'}
                        </span>
                      </td>
                      <td className="p-3">
                        <span
                          className={
                            'inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ' +
                            (c.human_takeover ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-500')
                          }
                        >
                          {c.human_takeover ? 'Yes' : 'No'}
                        </span>
                      </td>
                      <td className="p-3 text-right">
                        <button
                          className={selected ? primaryBtn + ' py-1.5 px-3 text-xs' : secondaryBtn + ' py-1.5 px-3 text-xs'}
                          disabled={busy}
                          onClick={() => run(() => select(c.ndr_id, true), { label: 'Opening case' + ELLIPSIS })}
                        >
                          {selected ? 'Viewing' : 'View'}
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            {!cases.length && (
              <p className="p-8 text-center text-sm text-slate-500">
                {hasFilters ? 'No matching cases found.' : 'No cases loaded. Enter the operator token and click Refresh.'}
              </p>
            )}
          </div>
          <div className="flex items-center justify-end gap-3 mt-3.5 text-sm text-slate-600">
            <button
              className={secondaryBtn + ' py-1.5 px-3'}
              disabled={offset === 0 || busy}
              onClick={() => run(() => load(Math.max(0, offset - limit)))}
            >
              <ChevronLeft size={16} /> Previous
            </button>
            <span className="tabular-nums font-medium">Page {Math.floor(offset / limit) + 1}</span>
            <button
              className={secondaryBtn + ' py-1.5 px-3'}
              disabled={cases.length < limit || busy}
              onClick={() => run(() => load(offset + limit))}
            >
              Next <ChevronRight size={16} />
            </button>
          </div>
        </section>
        {current && (
          <section ref={detailRef} className={panel + ' ring-1 ring-sky-200 scroll-mt-5'}>
            <div className="flex justify-between items-start flex-wrap gap-3 pb-4 border-b border-slate-200">
              <div>
                <div className="flex items-center flex-wrap gap-2">
                  <h2 className="font-bold text-lg text-slate-900 font-mono">{current.awb}</h2>
                  <span
                    className={
                      'inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset capitalize ' +
                      stateBadge(current.state)
                    }
                  >
                    {current.state}
                  </span>
                  <span className="inline-flex rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700 ring-1 ring-inset ring-indigo-200">
                    {current.language}
                  </span>
                  {current.human_takeover && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                      <UserCheck size={12} /> Takeover active
                    </span>
                  )}
                  {current.opted_out && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-700">
                      <Ban size={12} /> Opted out (STOP)
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  {current.ndr_id} {DOT} {current.brand || 'Brand unknown'} {DOT} {current.reason_code || 'No reason'}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  className={current.human_takeover ? amberBtn : secondaryBtn}
                  disabled={busy}
                  onClick={() =>
                    mutate(
                      current.human_takeover ? '/release' : '/takeover',
                      undefined,
                      current.human_takeover ? 'Release takeover' : 'Human takeover'
                    )
                  }
                >
                  <UserCheck size={15} />
                  {current.human_takeover ? 'Release takeover' : 'Human takeover'}
                </button>
                <button
                  className={secondaryBtn + ' p-2'}
                  title="Close case panel"
                  aria-label="Close case panel"
                  onClick={() => setDetail(null)}
                >
                  <X size={16} />
                </button>
              </div>
            </div>
            {caseError && (
              <div
                className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 flex items-center gap-2"
                role="alert"
              >
                <AlertTriangle size={16} className="shrink-0" />
                <span>{caseError}</span>
              </div>
            )}
            {caseNotice && (
              <div
                className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800 flex items-center gap-2"
                role="status"
              >
                <CheckCircle2 size={16} className="shrink-0" />
                <span>Outcome: {caseNotice}</span>
              </div>
            )}
            {current.human_takeover && (
              <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs md:text-sm text-amber-900">
                <strong>Human takeover is active:</strong> automated AI replies are intentionally paused for this case.
                Click <strong>Release takeover</strong> to re-enable the automated agent.
              </div>
            )}
            {current.opted_out && (
              <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs md:text-sm text-rose-900">
                <strong>Customer opted out (STOP):</strong> automated outbound messages are suppressed for this case.
              </div>
            )}
            <div className="grid lg:grid-cols-2 gap-5 mt-4">
              <div className="flex flex-col">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                    <MessageCircle size={16} className="text-emerald-600" />
                    Customer conversation {DOT} simulated
                  </h3>
                  <span className="text-xs text-slate-500 tabular-nums">{conversation.length} messages</span>
                </div>
                <div
                  ref={chatBoxRef}
                  className="chat-canvas rounded-2xl border border-slate-200 h-80 overflow-auto p-3.5 my-3 flex flex-col gap-2.5"
                >
                  {conversation.length ? (
                    conversation.map((m, i) => {
                      const outbound = m.direction === 'outbound'
                      return (
                        <div
                          key={i}
                          className={
                            'rounded-2xl px-3.5 py-2.5 max-w-[85%] text-sm whitespace-pre-wrap shadow-xs ' +
                            (outbound
                              ? 'bg-[#d9fdd3] text-slate-900 self-end rounded-br-sm border border-emerald-200/70'
                              : 'bg-white text-slate-900 self-start rounded-bl-sm border border-slate-200/80')
                          }
                        >
                          <div>{m.body}</div>
                          <div className="text-[11px] text-slate-500 mt-1">
                            {outbound ? 'AI agent' : 'Customer'} {DOT} {time(m.created_at)}
                          </div>
                        </div>
                      )
                    })
                  ) : (
                    <div className="m-auto text-center text-xs text-slate-500 bg-white/80 rounded-xl px-4 py-3 border border-slate-200/70">
                      No messages yet. Type a simulated customer reply below (or click a quick-fill chip).
                    </div>
                  )}
                </div>
                <div className="flex flex-wrap gap-1.5 mb-2.5">
                  {QUICK_REPLIES.map(chip => (
                    <button
                      key={chip.label}
                      type="button"
                      disabled={busy}
                      onClick={() => setReply(chip.text)}
                      className="text-xs rounded-full border border-slate-200 bg-slate-50 hover:bg-sky-50 hover:border-sky-300 px-2.5 py-1 text-slate-600 transition disabled:opacity-50"
                    >
                      {chip.label}
                    </button>
                  ))}
                </div>
                <form className="flex gap-2 items-end" onSubmit={handleSendReply}>
                  <textarea
                    className="flex-1 text-sm resize-none"
                    rows={2}
                    value={reply}
                    onChange={e => setReply(e.target.value)}
                    onKeyDown={e => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault()
                        handleSendReply()
                      }
                    }}
                    placeholder="Type a simulated customer reply (Enter to send, Shift+Enter for newline)"
                    maxLength={4000}
                  />
                  <button className={primaryBtn + ' h-11'} disabled={busy || !reply.trim()} type="submit">
                    <Send size={15} /> Send
                  </button>
                </form>
              </div>
              <div>
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold text-slate-900">Shipment timeline</h3>
                  <button
                    className={secondaryBtn + ' py-1.5 px-3 text-xs'}
                    disabled={busy}
                    onClick={() => mutate('/refresh-shipment', undefined, 'Shipment refresh')}
                  >
                    <RefreshCw size={14} /> Read-only refresh
                  </button>
                </div>
                <p className="text-xs text-slate-600 my-3 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                  {detail.shipment_observation
                    ? detail.shipment_observation.status + ' ' + DOT + ' ' + time(detail.shipment_observation.checked_at)
                    : 'Not checked yet'}
                </p>
                <ol className="space-y-2.5 max-h-60 overflow-auto pr-1">
                  {timeline.length ? (
                    timeline.map((event, i) => (
                      <li className="border-l-2 border-sky-500 bg-sky-50/40 rounded-r-lg px-3 py-2 text-sm" key={i}>
                        <span className="font-medium text-slate-800 capitalize">
                          {String(event.event || '').replaceAll('_', ' ')}
                        </span>
                        <p className="text-xs text-slate-500 mt-0.5">{time(event.at)}</p>
                      </li>
                    ))
                  ) : (
                    <li className="text-xs text-slate-500">No shipment events recorded yet.</li>
                  )}
                </ol>
                {current.pending_action && (
                  <div className="mt-4 bg-amber-50 border border-amber-200 p-4 rounded-xl">
                    <p className="font-semibold text-amber-950 capitalize">
                      {current.pending_action.replaceAll('_', ' ')} {DOT}{' '}
                      {current.action_confirmed ? 'Confirmed' : 'Awaiting confirmation'}
                    </p>
                    <p className="text-xs text-amber-900/80 mt-0.5">
                      Dispatch status: {detail.dispatch_status ?? 'Not dispatched'}
                    </p>
                    <div className="flex gap-2 mt-3 flex-wrap">
                      <button
                        className={primaryBtn + ' text-xs py-1.5'}
                        disabled={busy || !current.action_confirmed || Boolean(detail.dispatch_status)}
                        onClick={() => mutate('/execute-action', { payload: {} }, 'Execute TMS')}
                      >
                        Execute TMS
                      </button>
                      <button
                        className={secondaryBtn + ' text-xs py-1.5'}
                        disabled={busy || !['uncertain', 'accepted_unverified'].includes(detail.dispatch_status)}
                        onClick={() => mutate('/reconcile-action', undefined, 'Reconcile')}
                      >
                        Reconcile read-only
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
            <details className="mt-5 pt-4 border-t border-slate-200">
              <summary className="cursor-pointer font-semibold text-sm text-slate-700 hover:text-slate-900">
                Audit trail ({audit.length})
              </summary>
              <ul className="text-xs text-slate-600 space-y-1.5 mt-2.5 max-h-48 overflow-auto">
                {audit.length ? (
                  audit.map((a, i) => (
                    <li className="rounded-lg bg-slate-50 px-3 py-1.5" key={i}>
                      <span className="text-slate-500 tabular-nums">{time(a.created_at)}</span> {DOT}{' '}
                      <span className="font-medium text-slate-800">{a.action}</span>
                    </li>
                  ))
                ) : (
                  <li>No audit entries yet.</li>
                )}
              </ul>
            </details>
          </section>
        )}
        <section className={panel}>
          <h2 className="font-semibold text-slate-900 mb-3">Scheduled jobs</h2>
          <div className="max-h-72 overflow-auto rounded-xl border border-slate-200">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-slate-600 text-xs uppercase tracking-wide sticky top-0">
                <tr>
                  {['Case', 'Kind', 'Due', 'State', 'Attempts'].map(k => (
                    <th className="p-3 whitespace-nowrap" key={k}>
                      {k}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.length ? (
                  jobs.map(j => (
                    <tr className="hover:bg-slate-50 transition" key={j.key}>
                      <td className="p-3 font-medium whitespace-nowrap">{j.ndr_id}</td>
                      <td className="p-3 whitespace-nowrap">{j.kind}</td>
                      <td className="p-3 whitespace-nowrap tabular-nums text-xs text-slate-600">{time(j.due_at)}</td>
                      <td className="p-3">
                        <span
                          className={
                            'inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset capitalize ' +
                            jobBadge(j.state)
                          }
                        >
                          {j.state}
                        </span>
                      </td>
                      <td className="p-3 tabular-nums">{j.attempts}</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td className="p-6 text-center text-slate-500" colSpan={5}>
                      No scheduled jobs yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  )
}
createRoot(document.getElementById('root')).render(<App />)
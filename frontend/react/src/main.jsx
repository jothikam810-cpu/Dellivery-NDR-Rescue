import React, {useState, useEffect, useCallback} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity, Truck, RefreshCw, ShieldCheck, Search, MessageCircle, Clock, ChevronRight, ChevronLeft} from 'lucide-react'
import {ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid} from 'recharts'
import './style.css'

const button = 'inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 font-semibold text-sm bg-sky-700 text-white hover:bg-sky-800 disabled:opacity-50'
const secondary = 'inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 font-semibold text-sm bg-white border border-slate-300 hover:bg-slate-100'
const panel = 'rounded-2xl border border-slate-200 bg-white p-5 shadow-sm'
const pretty = x => x == null ? 'Not measured' : String(x)
const time = x => x ? new Date(x).toLocaleString() : '—'
const blankFilters = {search:'', state:'', brand:'', reason_code:'', language:'', opted_out:'', human_takeover:''}
function App() {
  const [token,setToken] = useState('')
  const [filters,setFilters] = useState(blankFilters)
  const [cases,setCases] = useState([])
  const [metrics,setMetrics] = useState(null)
  const [jobs,setJobs] = useState([])
  const [offset,setOffset] = useState(0)
  const [detail,setDetail] = useState(null)
  const [reply,setReply] = useState('')
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [notice,setNotice] = useState('')
  const [simulatorSeeded,setSimulatorSeeded] = useState(false)
  const [scenario,setScenario] = useState({volume:4000,targetRate:30,outreachCost:5,savedPerRescue:150})
  const limit=50
  useEffect(()=>{
    if(!metrics || simulatorSeeded)return
    setScenario(current=>({
      ...current,
      outreachCost: metrics.cost_per_rescued_shipment_inr != null && metrics.cost_per_rescued_shipment_inr >= 0
        ? metrics.cost_per_rescued_shipment_inr
        : current.outreachCost,
    }))
    setSimulatorSeeded(true)
  },[metrics,simulatorSeeded])
  const rescuedShipments=Math.round((Number(scenario.volume)||0)*(Number(scenario.targetRate)||0)/100)
  const totalOutreachCost=(Number(scenario.volume)||0)*(Number(scenario.outreachCost)||0)
  const grossRtoSaved=rescuedShipments*(Number(scenario.savedPerRescue)||0)
  const netMonthlySavings=grossRtoSaved-totalOutreachCost
  const projectedCostPerRescue=rescuedShipments>0?totalOutreachCost/rescuedShipments:0
  const api=useCallback(async (path,method='GET',payload) => {
    const response=await fetch(path,{method,headers:{Authorization:'Bearer '+token,...(payload!==undefined?{'Content-Type':'application/json'}:{})},...(payload!==undefined?{body:JSON.stringify(payload)}:{})})
    let data; try {data=await response.json()} catch {data={}}
    if(!response.ok) throw Error(typeof data.detail==='string'?data.detail:'Request failed ('+response.status+')')
    return data
  },[token])
  const run=async task=>{setBusy(true);setError('');setNotice('');try{await task()}catch(e){setError(e.message)}finally{setBusy(false)}}
  const load=async (page=offset, currentFilters=filters)=>{
    const q=new URLSearchParams({limit,offset:page})
    Object.entries(currentFilters).forEach(([k,v])=>{if(v!=='')q.set(k,v)})
    const [c,m,j]=await Promise.all([api('/api/cases?'+q),api('/api/metrics'),api('/api/jobs')])
    setCases(c);setMetrics(m);setJobs(j);setOffset(page)
  }
  const select=async id=>setDetail(await api('/api/cases/'+encodeURIComponent(id)))
  const casePath=detail?'/api/cases/'+encodeURIComponent(detail.case.ndr_id):''
  const mutate=async (suffix,payload)=>{
    if(!detail)return
    await run(async()=>{const result=await api(casePath+suffix,'POST',payload);await select(detail.case.ndr_id);await load();setNotice(result.outcome?result.outcome.replaceAll('_',' '):'Updated')})
  }
  const kpis=metrics?[
    ['Shipments',metrics.shipment_count??metrics.case_count,Truck],
    ['Contacted · simulated',metrics.contacted_shipments,MessageCircle],
    ['Resolved shipments',metrics.resolved_shipments,ShieldCheck],
    ['Escalated cases',metrics.escalated,Activity],
    ['Median resolution',metrics.median_resolution_minutes==null?null:metrics.median_resolution_minutes+' min',Clock],
    ['Verified post-action deliveries',metrics.rescued,Truck],
    ['Rescue rate · lower bound',metrics.rescued_percentage==null?null:metrics.rescued_percentage+'%',Activity],
    ['Cost per rescued shipment',metrics.cost_per_rescued_shipment_inr==null?null:'₹'+metrics.cost_per_rescued_shipment_inr,ShieldCheck],
    ['Outcome checks',metrics.rescue_checked_shipments==null?null:metrics.rescue_checked_shipments+'/'+metrics.rescue_eligible_shipments,ShieldCheck]
  ]:[]
  const chart=metrics?[{name:'Open',count:metrics.open},{name:'Resolved',count:metrics.resolved},{name:'Escalated',count:metrics.escalated}]:[]
  const current=detail?.case
  const hasFilters=Object.values(filters).some(value=>value!=='')
  return <div className="min-h-screen">
    <header className="bg-slate-900 text-white px-5 md:px-8 py-5"><div className="max-w-[1500px] mx-auto flex justify-between items-center flex-wrap gap-3"><div className="flex items-center gap-3"><div className="bg-sky-600 rounded-xl p-3"><Truck size={24}/></div><div><h1 className="font-bold text-xl">Dellivery NDR Rescue</h1><p className="text-slate-300 text-sm">Operations console</p></div></div><a className="text-sm text-sky-200 hover:underline" href="/">Legacy console</a></div></header>
    <main className="max-w-[1500px] mx-auto p-4 md:p-7 space-y-5">
      <section className={panel}><form className="flex flex-wrap items-end gap-3" onSubmit={e=>{e.preventDefault();run(()=>load(0))}}><label className="text-sm flex flex-col gap-1">Operator token<input type="password" autoComplete="off" value={token} onChange={e=>setToken(e.target.value)} required/></label><button className={button} disabled={busy||!token} type="submit"><RefreshCw size={16}/> Refresh</button><button type="button" className={secondary} disabled={busy||!token} onClick={()=>run(async()=>{const r=await api('/api/sync','POST');await load(0);setNotice('Imported '+r.created+' new cases')})}><Truck size={16}/> Sync TMS</button></form>
        {error&&<p className="mt-3 text-red-700" role="alert">{error}</p>}{notice&&<p className="mt-3 text-emerald-700" role="status">{notice}</p>}{busy&&<p className="mt-2 text-slate-500" role="status">Working…</p>}
      </section>
      {metrics&&<><div className="grid grid-cols-2 lg:grid-cols-3 gap-3">{kpis.map(([label,value,Icon])=><section key={label} className={panel}><Icon className="text-sky-700 mb-2" size={19}/><p className="text-lg md:text-2xl font-bold">{pretty(value)}</p><p className="text-slate-500 text-xs mt-1">{label}</p></section>)}</div><div className="grid lg:grid-cols-2 gap-4"><section className={panel}><h2 className="font-semibold mb-3">Case status</h2><div className="h-52"><ResponsiveContainer width="100%" height="100%"><BarChart data={chart}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="name"/><YAxis allowDecimals={false}/><Tooltip/><Bar dataKey="count" fill="#0369a1" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div></section><section className={panel}><h2 className="font-semibold mb-3">Outreach SLA & evidence</h2><div className="grid grid-cols-2 gap-3">{[['On time',metrics.outreach_sla_on_time],['Late',metrics.outreach_sla_late],['Unknown deadline',metrics.outreach_sla_unknown],['Overdue jobs',metrics.overdue_jobs]].map(([k,v])=><div className="rounded-lg bg-slate-50 p-3" key={k}><p className="font-bold text-xl">{pretty(v)}</p><p className="text-sm text-slate-600">{k}</p></div>)}</div><p className="text-xs text-slate-500 mt-3">{metrics.note}</p></section></div></>}
      {metrics&&<section className={panel}>
        <h2 className="font-semibold mb-1">Root-Cause Intelligence</h2>
        <p className="text-xs text-slate-500 mb-4">Deterministic aggregation from stored cases, not ML or a fabricated prediction.</p>
        {(metrics.root_cause_intelligence||[]).length?<div className="space-y-5">
          <div className="h-72 w-full"><ResponsiveContainer width="100%" height="100%"><BarChart layout="vertical" data={(metrics.root_cause_intelligence||[]).slice(0,8)} margin={{left:8,right:20,top:4,bottom:4}}><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" allowDecimals={false}/><YAxis type="category" dataKey="reason_code" width={220} tick={{fontSize:11}} interval={0}/><Tooltip/><Bar dataKey="total" fill="#0369a1" radius={[0,4,4,0]}/></BarChart></ResponsiveContainer></div>
          <div className="overflow-x-auto"><table className="min-w-[1050px] w-full text-sm text-left"><thead><tr>{['Reason','Cases','Share','Escalated','Opted out','Takeover','Scheduled','Rescued','Action'].map(x=><th className={'p-2 whitespace-nowrap '+(x==='Reason'?'sticky left-0 bg-white z-10':'')} key={x}>{x}</th>)}</tr></thead><tbody>{(metrics.root_cause_intelligence||[]).map(row=><tr className="border-t" key={row.reason_code}><td className="p-2 font-medium whitespace-nowrap sticky left-0 bg-white z-10">{row.reason_code}</td><td className="p-2 text-right">{row.total}</td><td className="p-2 text-right">{row.share_pct}%</td>{['escalated','opted_out','human_takeover','scheduled','rescued'].map(k=><td className="p-2 text-right" key={k}>{row.outcomes[k]??0}</td>)}<td className="p-2 min-w-56">{row.recommended_action}</td></tr>)}</tbody></table></div>
        </div>:<p className="text-sm text-slate-500">No stored cases available for root-cause aggregation.</p>}
      </section>}
      {metrics&&<section className={panel}>
        <h2 className="font-semibold mb-1">Business Impact Simulator</h2>
        <p className="text-xs text-slate-500 mb-4">Modeled scenario estimates, not live realized revenue or RTO savings.</p>
        <div className="grid md:grid-cols-4 gap-4">
          {[['volume','Monthly NDR volume',0,1000000],['targetRate','Target rescue rate (%)',0,100],['outreachCost','Outreach cost per case (₹)',0,10000],['savedPerRescue','RTO/re-attempt cost saved per rescue (₹)',0,10000]].map(([key,label,min,max])=><label className="text-sm flex flex-col gap-1" key={key}>{label}<input type="number" min={min} max={max} value={scenario[key]} onChange={e=>setScenario({...scenario,[key]:e.target.value})}/></label>)}
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 mt-5">
          {[['Estimated rescued shipments',rescuedShipments],['Total outreach cost','₹'+totalOutreachCost.toLocaleString('en-IN')],['Gross RTO cost saved','₹'+grossRtoSaved.toLocaleString('en-IN')],['Net monthly savings','₹'+netMonthlySavings.toLocaleString('en-IN')],['Projected cost per rescued','₹'+projectedCostPerRescue.toFixed(2)]].map(([label,value])=><div className="rounded-lg bg-slate-50 p-3" key={label}><p className="font-bold text-lg">{value}</p><p className="text-xs text-slate-600">{label}</p></div>)}
        </div>
        <p className={'text-sm font-semibold mt-3 '+(projectedCostPerRescue<=10?'text-emerald-700':'text-amber-700')}>{projectedCostPerRescue<=10?'Projected cost meets the < ₹10 target.':'Projected cost exceeds the < ₹10 target.'}</p>
      </section>}
      <section className={panel}><h2 className="font-semibold mb-4 flex items-center gap-2"><Search size={18}/> Shipment queue</h2><form className="flex flex-wrap items-end gap-2" onSubmit={e=>{e.preventDefault();run(()=>load(0))}}>
        {['search','brand','reason_code'].map(k=><label className="text-xs flex flex-col gap-1" key={k}>{({search:'NDR / AWB',brand:'Brand',reason_code:'Reason'})[k]}<input className="w-40" value={filters[k]} onChange={e=>setFilters({...filters,[k]:e.target.value})}/></label>)}
        {Object.entries({state:['open','resolved','escalated'],language:['en','hi','hinglish','ta'],opted_out:['true','false'],human_takeover:['true','false']}).map(([k,options])=><label key={k} className="text-xs flex flex-col gap-1">{k.replaceAll('_',' ')}<select value={filters[k]} onChange={e=>setFilters({...filters,[k]:e.target.value})}><option value="">All</option>{options.map(x=><option key={x}>{x}</option>)}</select></label>)}<button className={button} disabled={!token||busy}>Apply</button></form>
        <div className="overflow-x-auto mt-4"><table className="w-full text-sm text-left"><thead className="bg-slate-50 text-slate-600"><tr>{['NDR','AWB','Brand','Reason','Language','State','STOP','Takeover',''].map((x,i)=><th key={i} className="p-3">{x}</th>)}</tr></thead><tbody>{cases.map(c=><tr key={c.ndr_id} className="border-b border-slate-100 hover:bg-sky-50">{[c.ndr_id,c.awb,c.brand,c.reason_code,c.language,c.state,c.opted_out?'Yes':'No',c.human_takeover?'Yes':'No'].map((v,i)=><td key={i} className="p-3">{v??'—'}</td>)}<td><button className={secondary} disabled={busy} onClick={()=>run(()=>select(c.ndr_id))}>View</button></td></tr>)}</tbody></table>{!cases.length&&<p className="p-6 text-center text-slate-500">{hasFilters?'No matching cases found.':'No cases loaded. Enter the token and refresh.'}</p>}</div>
        <div className="flex items-center justify-end gap-3 mt-3 text-sm"><button className={secondary} disabled={offset===0||busy} onClick={()=>run(()=>load(Math.max(0,offset-limit)))}><ChevronLeft size={16}/> Previous</button>Page {Math.floor(offset/limit)+1}<button className={secondary} disabled={cases.length<limit||busy} onClick={()=>run(()=>load(offset+limit))}>Next <ChevronRight size={16}/></button></div>
      </section>
      {current&&<section className={panel}><div className="flex justify-between flex-wrap gap-2"><div><h2 className="font-semibold text-lg">{current.awb}</h2><p className="text-sm text-slate-500">{current.ndr_id} · {current.state} · {current.language}</p></div><button className={secondary} disabled={busy} onClick={()=>mutate(current.human_takeover?'/release':'/takeover')}>{current.human_takeover?'Release takeover':'Human takeover'}</button></div>
        <div className="grid lg:grid-cols-2 gap-4 mt-4"><div><h3 className="font-semibold">Customer conversation · simulated</h3><div className="bg-[#e9ede8] rounded-xl h-72 overflow-auto p-3 my-3 flex flex-col gap-2">{detail.conversation.map((m,i)=><div key={i} className={'rounded-xl p-3 max-w-[85%] text-sm whitespace-pre-wrap '+(m.direction==='outbound'?'bg-[#d9fdd3] self-end':'bg-white self-start')}>{m.body}<div className="text-xs text-slate-500 mt-1">{m.direction} · {time(m.created_at)}</div></div>)}</div><form className="flex gap-2 items-end" onSubmit={e=>{e.preventDefault();const text=reply.trim();if(!text)return;mutate('/simulate-turn',{text});setReply('')}}><textarea className="flex-1" value={reply} onChange={e=>setReply(e.target.value)} placeholder="Simulated customer reply" maxLength={4000}/><button className={button} disabled={busy||!reply.trim()}>Send</button></form></div>
        <div><div className="flex items-center justify-between"><h3 className="font-semibold">Shipment timeline</h3><button className={secondary} disabled={busy} onClick={()=>mutate('/refresh-shipment')}>Read-only refresh</button></div><p className="text-sm my-3">{detail.shipment_observation?detail.shipment_observation.status+' · '+time(detail.shipment_observation.checked_at):'Not checked yet'}</p><ol className="space-y-2 max-h-56 overflow-auto">{detail.shipment_observation?.timeline.map((event,i)=><li className="border-l-2 border-sky-500 px-3 py-1 text-sm" key={i}>{event.event.replaceAll('_',' ')}<p className="text-xs text-slate-500">{time(event.at)}</p></li>)}</ol>{current.pending_action&&<div className="mt-4 bg-amber-50 border border-amber-100 p-3 rounded-lg"><p className="font-semibold">{current.pending_action.replaceAll('_',' ')} · {current.action_confirmed?'Confirmed':'Awaiting confirmation'}</p><p className="text-sm">{detail.dispatch_status??'Not dispatched'}</p><div className="flex gap-2 mt-2 flex-wrap"><button className={button} disabled={busy||!current.action_confirmed||Boolean(detail.dispatch_status)} onClick={()=>mutate('/execute-action',{payload:{}})}>Execute TMS</button><button className={secondary} disabled={busy||!['uncertain','accepted_unverified'].includes(detail.dispatch_status)} onClick={()=>mutate('/reconcile-action')}>Reconcile read-only</button></div></div>}</div></div>
        <details className="mt-4"><summary className="cursor-pointer font-semibold">Audit trail</summary><ul className="text-sm space-y-1 mt-2">{detail.audit.map((a,i)=><li key={i}>{time(a.created_at)} · {a.action}</li>)}</ul></details>
      </section>}
      <section className={panel}><h2 className="font-semibold mb-3">Scheduled jobs</h2><div className="max-h-64 overflow-auto"><table className="w-full text-sm text-left"><thead><tr>{['Case','Kind','Due','State','Attempts'].map(k=><th className="p-2" key={k}>{k}</th>)}</tr></thead><tbody>{jobs.map(j=><tr className="border-b border-slate-100" key={j.key}>{[j.ndr_id,j.kind,time(j.due_at),j.state,j.attempts].map((x,i)=><td className="p-2" key={i}>{x}</td>)}</tr>)}</tbody></table></div></section>
    </main>
  </div>
}
createRoot(document.getElementById('root')).render(<App/>)

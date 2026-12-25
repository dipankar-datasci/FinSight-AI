import React,{useEffect,useState,useMemo} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

async function api(path,options){
 const response=await fetch(path,options);
 if(!response.ok){const body=await response.json().catch(()=>({}));throw new Error(typeof body.detail==='string'?body.detail:response.statusText);}
 return response.json();
}
const human=s=>s?.replaceAll('_',' ').replace(/\bpct\b/,'(%)')||'';
const display=(v,unit)=>{const n=Number(v);if(!Number.isFinite(n))return '—';if(unit==='USD'){if(Math.abs(n)>=1e9)return '$'+(n/1e9).toFixed(2)+'B';if(Math.abs(n)>=1e6)return '$'+(n/1e6).toFixed(2)+'M';return '$'+n.toLocaleString('en-US');}return n.toFixed(2)+(unit==='percent'?'%':unit==='ratio'?'×':'');};
function Chart({rows}){
 const metrics=[...new Set(rows.filter(r=>r.status==='ok').map(r=>r.metric))];
 const [metric,setMetric]=useState(metrics[0]||'');
 const m=metrics.includes(metric)?metric:metrics[0];
 const data=rows.filter(r=>r.metric===m&&r.status==='ok');
 if(!data.length)return null;
 const max=Math.max(1,...data.map(r=>Math.abs(Number(r.value))));
 return <section className="panel chart"><div className="section-head"><h3>Financial comparison</h3><select aria-label="Chart metric" value={m} onChange={e=>setMetric(e.target.value)}>{metrics.map(x=><option key={x} value={x}>{human(x)}</option>)}</select></div>
 <div className="bars">{data.map((r,i)=><div className="bar-row" key={i}><span>{r.ticker} · FY{r.fiscal_year}</span><div className="bar-track"><div title={r.value} className={'bar '+(Number(r.value)<0?'negative':'')} style={{width:Math.max(1,Math.abs(Number(r.value))/max*100)+'%'}}/></div><strong>{display(r.value,r.unit)}</strong></div>)}</div>
 <small>Bar lengths represent magnitudes; negative values are marked in red. Values reflect reported fiscal periods.</small></section>
}
function App(){
 const [universe,setUniverse]=useState(null),[error,setError]=useState(''),[health,setHealth]=useState(null);
 const [tickers,setTickers]=useState([]),[years,setYears]=useState([]),[question,setQuestion]=useState(''),[mode,setMode]=useState('agentic');
 const [result,setResult]=useState(null),[busy,setBusy]=useState(false),[tab,setTab]=useState('Research'),[selected,setSelected]=useState(null),[evals,setEvals]=useState(null);
 const refresh=async()=>{setError('');try{const [u,h]=await Promise.all([api('/api/v1/universe'),api('/health')]);setUniverse(u);setHealth(h);if(u.companies.length){setTickers([u.companies[0].ticker]);setYears([Math.max(...u.companies[0].years.map(y=>y.year))]);}}catch(e){setError(e.message);}};
 useEffect(()=>{refresh()},[]);
 useEffect(()=>{if(tab==='Evaluation')api('/api/v1/evaluations').then(setEvals).catch(e=>setError(e.message))},[tab]);
 const allYears=useMemo(()=>[...new Set((universe?.companies||[]).flatMap(c=>c.years.map(y=>y.year)))].sort(),[universe]);
 const toggle=(v,list,set)=>set(list.includes(v)?list.filter(x=>x!==v):[...list,v]);
 const examples=universe?.kind==='synthetic'?["What supply chain risks are disclosed?","Calculate operating margin.","Compare revenue growth and operating margin.","Compare how risk disclosures changed."]:["What supply chain risks are disclosed?","Calculate operating margin.","Compare revenue growth and operating margin.","How did regulatory risk disclosures change?"];
 const run=async(e)=>{e.preventDefault();setBusy(true);setError('');setSelected(null);setResult(null);try{setResult(await api('/api/v1/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,tickers,fiscal_years:years,mode})}));setTab('Research')}catch(e){setError(e.message)}finally{setBusy(false)}};
 const citeMap=Object.fromEntries((result?.citations||[]).map((e,i)=>[e.id,{...e,number:i+1}]));
 const citeButtons=ids=>(ids||[]).map(id=><button key={id} className="citation" title="Inspect evidence" onClick={()=>setSelected(citeMap[id])}>[{citeMap[id]?.number||'?' }]</button>);
 return <div className="app">
 <header><div className="brand"><div className="logo"><span>F</span></div><div><strong>FinSight</strong><small>CORPORATE INTELLIGENCE</small></div></div><nav>{['Research','Evaluation'].map(t=><button key={t} className={tab===t?'active':''} onClick={()=>setTab(t)}>{t}</button>)}</nav><div className="health"><span className={universe?'dot':'dot offline'}/>{universe?'Snapshot ready':'Setup required'}</div></header>
 <main className="workspace">
 <aside><div className="aside-head"><h2>Research scope</h2><p>Select reporting companies and years.</p></div>
 {!universe?<button onClick={refresh}>Retry connection</button>:<>
 <div className={'snapshot '+(universe.kind==='synthetic'?'synthetic':'')}><strong>{universe.kind==='synthetic'?'Fictional demo dataset':'SEC filing snapshot'}</strong><span>{universe.snapshot}</span><small>{universe.embedding} embeddings · {health?.backend} backend · {health?.query_router||"legacy"} router</small></div>
 <h3>Companies</h3>{universe.companies.map(c=><label className={'company '+(tickers.includes(c.ticker)?'checked':'')} key={c.ticker}><input type="checkbox" checked={tickers.includes(c.ticker)} onChange={()=>toggle(c.ticker,tickers,setTickers)}/><span><b>{c.ticker}</b><small>{c.name}</small></span></label>)}
 <h3>Fiscal years</h3><div className="years">{allYears.map(y=><button className={years.includes(y)?'chosen':''} key={y} onClick={()=>toggle(y,years,setYears)}>FY{y}</button>)}</div>
 <h3>Retrieval mode</h3><select value={mode} onChange={e=>setMode(e.target.value)}>{['agentic','reranked','hybrid','dense','sparse'].map(x=><option key={x} value={x}>{human(x)}</option>)}</select>
 <div className="aside-foot"><small>Historical research only. Not investment recommendations.</small></div></>}
 </aside>
 <div className="content">
 {error&&<div className="alert" role="alert">{error}</div>}
 {tab==='Evaluation'?<><div className="page-title"><h1>Evaluation</h1><p>Measured benchmark results from a configured run.</p></div>{!evals?.available?<section className="panel empty"><h2>No report selected</h2><p>{evals?.message||'Loading results…'}</p><code>finsight evaluate --help</code></section>:<section className="panel"><h3>Run comparison</h3><small>{evals.config?.dataset_kind} · {evals.config?.backend} · {evals.config?.snapshot} · {evals.config?.query_router||"legacy (pre-upgrade)"} router</small><div className="table-wrap"><table><thead><tr><th>System</th><th>Cases</th><th>Task success</th><th>Numeric accuracy</th><th>Recall</th><th>Median ms</th></tr></thead><tbody>{Object.entries(evals.metrics).map(([k,v])=><tr key={k}><td>{k}</td><td>{v.n}</td>{[v.task_success,v.numeric_accuracy,v.retrieval_passage_recall].map((a,i)=><td key={i}>{a==null?'—':(a*100).toFixed(1)+'%'}</td>)}<td>{v.median_latency_ms??'—'}</td></tr>)}</tbody></table></div></section>}</>:<>
 <div className="page-title"><div><h1>Financial research</h1><p>Compare company fundamentals and investigate disclosed risks using traceable evidence.</p></div></div>
 <form className="panel query" onSubmit={run}><label htmlFor="question">Research question</label><textarea id="question" placeholder="Compare operating margins and explain disclosed business risks…" rows="3" required maxLength={1200} value={question} onChange={e=>setQuestion(e.target.value)}/><div className="query-footer"><span>{tickers.join(', ')||'No company'} · {years.slice().sort().map(y=>'FY'+y).join(', ')||'No year'}</span><button disabled={busy||!universe||!question.trim()} className="primary" type="submit">{busy?'Analyzing…':'Analyze'}</button></div></form>
 <div className="examples">{examples.map(q=><button key={q} onClick={()=>setQuestion(q)}>{q}</button>)}</div>
 {busy&&<section className="panel empty" aria-live="polite"><div className="spinner"/><h2>Analyzing evidence</h2><p>Retrieval, financial tools and verification are running. Local model inference may take a minute.</p></section>}
 {!result&&!busy&&<section className="panel empty initial"><div className="empty-icon">↗</div><h2>Start a research question</h2><p>Results will include filing excerpts, deterministic calculations, company comparisons and execution traces.</p></section>}
 {result&&<>
 <div className="result-head"><div><h2>Analysis results</h2><span className={'status '+result.status}>{human(result.status)}</span></div><small>{result.duration_ms.toFixed(0)} ms · {result.model_backend} · {result.embedding_backend} · {result.query_router||"legacy"} router</small></div>
 {result.missing.length>0&&<div className="alert"><b>Coverage notes</b><ul>{result.missing.map((m,i)=><li key={i}>{m}</li>)}</ul></div>}
 {result.table.length>0&&<section className="panel"><h3>Financial metrics</h3><p className="muted">Exact underlying amounts and period ends are available in evidence.</p><div className="table-wrap"><table><thead><tr><th>Company</th><th>Fiscal year / end</th><th>Metric</th><th>Value</th><th>Evidence</th></tr></thead><tbody>{result.table.map((r,i)=><tr key={i}><td><b>{r.ticker}</b></td><td>FY{r.fiscal_year}<small>{r.period_end||'—'}</small></td><td>{human(r.metric)}</td><td title={r.value}>{r.status==='ok'?display(r.value,r.unit):'N/A'}</td><td>{citeButtons(r.evidence_ids)}</td></tr>)}</tbody></table></div></section>}
 <Chart key={result.request_id} rows={result.table}/>
 {result.risk_comparison.map(r=><section className="panel" key={r.ticker}><h3>{r.ticker} · Disclosure comparison</h3><div className="pair">{[r.earlier,r.later].map(c=><div key={c.fiscal_year}><b>FY{c.fiscal_year}</b><p>{c.text} {citeButtons(c.evidence_ids)}</p></div>)}</div><b>{r.assessment}</b><p className="muted">{r.qualification}</p></section>)}
 {result.claims.length>0&&<section className="panel"><h3>Relevant filing evidence</h3>{result.claims.map((c,i)=><div className="claim" key={i}><span>{c.ticker} · FY{c.fiscal_year} · Source excerpt</span><p>{c.text} {citeButtons(c.evidence_ids)}</p></div>)}</section>}
 {result.calculations.length>0&&<details className="panel"><summary>Calculation lineage ({result.calculations.length})</summary>{result.calculations.map(c=><div className="claim" key={c.calculation_id}><b>{c.ticker} FY{c.fiscal_year} · {human(c.metric)}</b><p>{c.formula} = {display(c.value,c.unit)}</p>{c.inputs.map((f,i)=><div key={i}><small>{human(f.metric)} · {f.period_end} · {f.value} {f.unit}</small></div>)}</div>)}</details>}
 <details className="panel"><summary>Agent execution trace ({result.trace.length} steps)</summary>{result.trace.map((n,i)=><div className="trace" key={i}><span className="dot"/><b>{human(n.node)}</b><span>{n.duration_ms} ms</span>{n.tools&&<small>{n.tools.map(t=>t.tool).join(' · ')}</small>}{n.metric_mappings?.length>0&&<small>{n.metric_mappings.map(m=>m.span+" → "+human(m.metric)+" ("+human(m.method)+")").join(" · ")}</small>}{n.warning&&<small>{n.warning}</small>}</div>)}</details>
 <section className="panel"><h3>Sources ({result.citations.length})</h3>{result.citations.map((c,i)=><button className="source-line" key={c.id} onClick={()=>setSelected({...c,number:i+1})}><b>[{i+1}] {c.ticker} FY{c.fiscal_year}</b><span>{c.locator}</span><span>View →</span></button>)}</section>
 <p className="muted">{result.limitations.join(' ')}</p></>}
 </>}
 </div></main>
 {selected&&<div className="overlay" onClick={()=>setSelected(null)}><section className="drawer" role="dialog" aria-modal="true" aria-label="Source evidence" onClick={e=>e.stopPropagation()}><div className="section-head"><h2>Evidence [{selected.number}]</h2><button onClick={()=>setSelected(null)}>Close</button></div><div className="snapshot"><b>{selected.ticker} · FY{selected.fiscal_year}</b><small>{selected.kind} · {selected.locator}</small></div><p className="evidence-text">{selected.text}</p>{selected.source_url?.startsWith('https://www.sec.gov/')?<a href={selected.source_url} target="_blank" rel="noreferrer">Open original SEC filing ↗</a>:<p className="muted">Fictional fixture; no external filing.</p>}</section></div>}
 </div>
}
createRoot(document.getElementById('root')).render(<App/>);

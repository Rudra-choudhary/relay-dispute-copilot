import React,{useState as state,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {Inbox,History,ChartNoAxesColumn,BookOpen,Search,SlidersHorizontal,ChevronDown,ChevronRight,ChevronLeft,Sparkles,Check,X,Database,Store,ShieldCheck,ShoppingBag,Leaf,Coffee,Bike,Book,Package,Flower,Palette,Mountain,ArrowUpRight,ArrowLeft,RotateCcw,MessageSquareText,Layers,FlaskConical,Clock3,ReceiptText,Info,FileText,ClipboardCheck,AlertCircle,LogOut,Download} from 'lucide-react'
import './style.css'

const routes={human:'Human review',security:'Security',billing:'Billing',orders:'Orders',monitor:'Monitoring',credits:'Credits'}
const labels={access:'Unauthorized payment',duplicate:'Duplicate charge',delivery:'Missing delivery',amount:'Incorrect amount',refund:'Missing refund'}
const nav={Inbox,Activity:History,Analytics:ChartNoAxesColumn,Policies:BookOpen}
const actionText={approve:'Approved',reject:'Rejected',reopen:'Reopened'}
const fileNames={'access.md':'Account access','billing.md':'Billing errors','fulfillment.md':'Orders and credits'}
const reasons={'review required':'The live review did not confirm the draft against all evidence checks. Hold the recommendation for a specialist.','missing transaction':'The transaction could not be found. Confirm the payment reference.','multiple issues':'The complaint raises multiple issues. Review each allegation separately.','topic mismatch':'The claim and the top policy passage point to different issues.','compound complaint':'Check whether the complaint describes more than one issue.','missing or conflicting evidence':'Check the missing or conflicting transaction details before choosing a route.','low confidence':'The retrieval score is below the review threshold. Confirm the issue with the customer.','no lexical support':'The complaint lacks a clear policy keyword. Ask for more details.'}
const cash=n=>n==null?'—':(n/100).toLocaleString('en-US',{style:'currency',currency:'USD'})
const merchant=c=>c.facts?.merchant||'Unknown merchant'
const issue=c=>c.topics.length>1?'Multiple issues':labels[c.topics[0]]||'Unclassified dispute'
const closed=e=>e&&e.action!=='reopen'
const pct=([a,b])=>(a/b*100).toFixed(1)+'%'
function Mark({c}){
 const m=merchant(c)
 const k=['Oak','Lake','Peak','City','Finch','Clay','Moss','Bay','North','Field'].findIndex(x=>m.startsWith(x))
 const Icon=[Leaf,Coffee,Mountain,Bike,Book,Palette,Flower,ShoppingBag,FileText,Package][k]||Store
 return <span className={'mark m'+k}><Icon size={19}/></span>
}
function Events({list,open}){
 return list.length?list.map(e=><div className="event" key={e.seq}><span className="icon"><Clock3/></span><div>{open&&<button className="link" onClick={()=>open(e.cid)}>{e.cid} <ArrowUpRight/></button>} <b>{actionText[e.action]}</b> {e.action!=='reopen'&&' · '+routes[e.route]}<small>Reviewer · {new Date(e.created).toLocaleString()}</small>{e.note&&<p>{e.note}</p>}</div></div>):<div className="empty">No review actions yet.</div>
}
function Passage({id,p,active}){
 return <details className="passage"><summary><BookOpen/><b>{id}</b>{fileNames[p.source]}{active&&<em>Cited</em>}<ChevronDown className="end"/></summary><div><p>{p.quote}</p><code>{p.conditions}</code><small>Route · {routes[p.queue]}</small></div></details>
}
function Evidence({c}){
 const f=c.facts
 return <section><h3><Database/>Transaction evidence<span className="end sql">SQLite</span></h3>{!f?<p>No record found for {c.transaction}.</p>:<>
 <div className="facts">{[['Transaction',f.id],['Status',f.status],['Authentication',f.auth],['Receipt',cash(f.receipt_cents)],['Related debit',f.match_id||'None'],['Match status',f.peer==='none'?'—':f.peer],['Shipping',f.shipping?.replace('_',' ')],['Refund age',f.refund_days!=null?f.refund_days+' days':null]].map(([k,v],i)=>(i<6||v)&&<div key={k}><small>{k}</small><b>{v||'Unknown'}</b></div>)}</div>
 {c.related&&<div className="match"><Layers/> {c.related.id} · {c.related.merchant} · {cash(c.related.cents)} · {c.related.status}</div>}</>}</section>
}
function Detail({c,data,events,act,back,step,prev,next}){
 const [tab,setTab]=state('Overview')
 const d=c.decision,done=closed(events[0]),p=data.policies[d.citation],manual=d.queue==='human'
 return <div className="detail"><div className="scroll">
 <div className="row top"><button className="mobile" onClick={back}><ArrowLeft/>Inbox</button><b>Dispute {c.id}</b><span className={'pill '+(done?'done':'')}>{done?actionText[events[0].action]:'Awaiting review'}</span><div className="end row"><button aria-label="Previous dispute" disabled={!prev} onClick={()=>step(-1)}><ChevronLeft/></button><button aria-label="Next dispute" disabled={!next} onClick={()=>step(1)}><ChevronRight/></button></div></div>
 <div className="row title"><Mark c={c}/><div><h1>{merchant(c)}</h1><small>{issue(c)} · {c.transaction}</small></div><div className="end amount">{cash(c.facts?.cents)}<small>USD</small></div></div>
 <div className="quote"><MessageSquareText/><span>“{c.claim}”</span></div>
 <div className="tabs">{['Overview','Policy matches','History'].map(t=><button key={t} className={t===tab?'chosen':''} onClick={()=>setTab(t)}>{t}{t==='History'&&events.length>0?' ('+events.length+')':''}</button>)}</div>
 {tab==='Overview'?<>
 <section className="ai"><div className="row"><strong><Sparkles/>{c.live?'Live Groq review':'Offline recommendation'}</strong><span className="end score" title="Heuristic based on retrieval and topic agreement. Not a probability.">Match score · {Math.round(c.confidence*100)}%</span></div>
 <h2>{manual?'Send to human review':'Route to '+routes[d.queue]}</h2><p>{p?p.quote:reasons[d.reason]}</p>
 {p?<Passage id={d.citation} p={p} active/>:<button className="link" onClick={()=>setTab('Policy matches')}>Inspect potential matches <ChevronRight/></button>}
 {c.live&&<div className="liveinfo"><b>{c.live.model}</b> · {new Date(c.live.created).toLocaleString()}<br/>Draft · {routes[c.live.proposed]} {c.live.citation&&'['+c.live.citation+']'} · Evidence · {c.live.fact}<br/>Reviewer · {c.live.review} · {c.live.accepted?'Checks passed':'Withheld for review'} · {c.live.tokens} tokens</div>}
 {!done&&<div className="run"><button disabled={!data.groq} onClick={()=>act('infer')}><Sparkles/>{c.live?'Run again':'Run live Groq'}</button><small>{data.groq?'Uses two API calls':'Groq key not configured'}</small></div>}</section>
 <Evidence c={c}/>
 {c.saved&&<section><details><summary><History/>Saved Groq draft <ChevronDown className="end"/></summary><p>{c.saved.note}</p><small>Earlier model verdict · {c.saved.review} · Final queue · {routes[c.saved.final]}</small></details></section>}</>:tab==='Policy matches'?<section><h3><BookOpen/>Retrieved passages</h3><p>Ranked by hybrid search and transaction evidence. Only cited passages support the current recommendation.</p>{c.hits.map(i=><Passage key={i} id={i} p={data.policies[i]} active={i===d.citation}/>)}</section>:<section><h3><History/>Review history</h3><Events list={events}/>{data.runs.filter(r=>r.cid===c.id).map(r=><p key={r.seq}>Groq · {new Date(r.created).toLocaleString()} · {routes[r.decision.queue]} · {r.review}</p>)}</section>}
 </div><footer>{done?<><b>{actionText[events[0].action]} · {routes[events[0].route]}</b><button className="end" onClick={()=>act('reopen')}><RotateCcw/>Reopen</button></>:<><span className="hint"><ShieldCheck/>Simulation only</span><button className="end" onClick={()=>act('reject')}><X/>Reject</button><button className="primary" onClick={()=>act('approve')}><Check/>Approve {manual?'referral':'route'}</button></>}</footer></div>
}
function Modal({c,action,close,submit}){
 const [note,setNote]=state(''),[error,setError]=state(''),[busy,setBusy]=state(false)
 const ref=useRef()
 useEffect(()=>{ref.current.showModal()},[])
 const verb={infer:'Run live Groq',approve:'Approve',reject:'Reject',reopen:'Reopen'}[action]
 return <dialog ref={ref} onCancel={e=>{e.preventDefault();if(!busy)close()}}><form onSubmit={async e=>{e.preventDefault();setBusy(true);try{await submit(note)}catch(err){setBusy(false);setError(err.message)}}}>
 <h2>{verb} · {c.id}</h2><p>{action==='infer'?'Send this synthetic claim, transaction and retrieved policies to Groq for drafting and review. This uses API quota and updates the proposed route.':action==='approve'?'Record the proposed route to '+routes[c.decision.queue]+'.':action==='reject'?'Reject the suggestion and mark this case for human review.':'Return this dispute to the open inbox.'} This only updates the simulation.</p>
 {action!=='infer'&&<label>Review note {action==='reject'?'(required)':'(optional)'}<textarea autoFocus maxLength={1000} rows={4} placeholder="Explain your decision…" value={note} onChange={e=>setNote(e.target.value)}/></label>}
 {error&&<p role="alert">{error}</p>}<div className="row"><button className="end" disabled={busy} type="button" onClick={close}>Cancel</button><button className="primary" disabled={busy||(action==='reject'&&!note.trim())}>{busy?'Working…':verb}</button></div></form></dialog>
}
function Other({page,data,open}){
 const m=data.metrics
 return <main className="other"><h1>{page}</h1>{page==='Activity'?<section><h3><History/>Review log<button className="link end" onClick={()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({events:data.events,runs:data.runs},null,2)],{type:'application/json'}));a.download='relay-history.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)}}><Download/>Export history</button></h3><Events list={data.events} open={open}/></section>:page==='Policies'?Object.entries(fileNames).map(([file,name])=><section key={file}><h3><BookOpen/>{name}</h3>{Object.entries(data.policies).filter(([i,p])=>p.source===file).map(([i,p])=><Passage key={i} id={i} p={p}/>)}</section>):<>
 <p>Saved offline evaluation · 500 synthetic disputes and 100 public complaints</p>
 <section><h3><ChartNoAxesColumn/>Synthetic passage recall at three</h3>{Object.entries(m.all.retrieval).map(([k,v])=><div className="bar" key={k}><span>{k}</span><div><div style={{width:pct(v.recall)}}/></div><b>{pct(v.recall)}</b></div>)}</section>
 <section><h3><ClipboardCheck/>Live review progress</h3><p>{data.cases.filter(c=>closed(data.events.find(e=>e.cid===c.id))).length} of {data.cases.length} disputes reviewed. This count is independent of the saved benchmark.</p></section>
 <section><h3><Info/>Public complaint sample</h3><p>Embedding search found the labeled policy family in {m.public.retrieval.semantic.hit[0]} of 100 cases. No matching SQL records were available.</p></section></>}</main>
}
async function post(url,body){
 const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
 if(res.status===401&&url!=='/api/login'){location.reload();throw Error('Session expired.')}
 const result=await res.json()
 if(!res.ok)throw Error(typeof result.detail==='string'?result.detail:'Unable to complete the request.')
 return result
}
function Login({create,load}){
 const [password,set]=state(''),[error,fail]=state(''),[busy,wait]=state(false)
 return <main className="auth"><form onSubmit={async e=>{e.preventDefault();wait(true);try{await post('/api/login',{password,create});await load()}catch(err){fail(err.message)}finally{wait(false)}}}>
 <div className="row"><ShieldCheck/>Relay · Dispute operations</div>
 <h1>{create?'Set up local access':'Reviewer sign-in'}</h1>
 <p>{create?'Create a password of at least 15 characters for this local workspace.':'Enter the reviewer password to open the dispute inbox.'}</p>
 <label>Password<input autoFocus required minLength={create?15:1} maxLength={256} type="password" autoComplete={create?'new-password':'current-password'} value={password} onChange={e=>set(e.target.value)}/></label>
 {error&&<p role="alert">{error}</p>}<button className="primary" disabled={busy}>{create?'Create password':'Sign in'}<ChevronRight/></button></form></main>
}
function App(){
 const [session,auth]=state(null)

 const [data,setData]=state(null),[page,setPage]=state('Inbox'),[selected,select]=state('D04'),[filter,setFilter]=state('Open'),[q,query]=state(''),[route,setRoute]=state(''),[showFilter,toggle]=state(false),[action,act]=state(null),[focus,setFocus]=state(false),[failed,fail]=state(false)
 const search=useRef(),list=useRef()
 async function load(){try{const status=await (await fetch('/api/session')).json();auth(status);if(!status.authenticated){setData(null);return}const r=await fetch('/api/workspace');if(!r.ok)throw Error();setData(await r.json());fail(false)}catch{fail(true)}}
 useEffect(()=>{load();const key=e=>{if((e.metaKey||e.ctrlKey)&&e.key==='k'&&search.current){e.preventDefault();search.current.focus()}};document.addEventListener('keydown',key);return()=>document.removeEventListener('keydown',key)},[])
 if(failed)return <button onClick={load}>Workspace unavailable · Retry</button>
 if(session&&!session.authenticated)return <Login create={session.setup} load={load}/>
 if(!data)return <div className="empty">Opening Relay…</div>
 const latest=new Map(data.events.slice().reverse().map(e=>[e.cid,e]))
 const pending=data.cases.filter(c=>!closed(latest.get(c.id))).length
 const runs=new Map(data.runs.slice().reverse().map(r=>[r.cid,r]))
 const all=[data.cases[3],...data.cases.filter(c=>c.id!=='D04')].map(c=>runs.has(c.id)?{...c,live:runs.get(c.id),decision:runs.get(c.id).decision}:c)
 const visible=all.filter(c=>(filter==='All'||(filter==='Open'?!closed(latest.get(c.id)):closed(latest.get(c.id))))&&(!route||c.decision.queue===route)&&[c.id,merchant(c),c.transaction,c.claim,issue(c)].join(' ').toLowerCase().includes(q.trim().toLowerCase()))
 const c=visible.find(r=>r.id===selected)||visible[0],ix=visible.indexOf(c)
 const events=data.events.filter(e=>e.cid===c?.id)
 function choose(id){select(id);setFocus(true)}
 function open(id){setPage('Inbox');query('');setRoute('');setFilter('All');choose(id)}
 async function submit(note){
 const version={version:events[0]?.seq||0,run:c.live?.seq||0}
 if(action==='infer'){
  const run=await post('/api/cases/'+c.id+'/infer',version)
  setData({...data,runs:[run,...data.runs]});act(null);setRoute('');select(c.id);return
 }
 const event=await post('/api/cases/'+c.id+'/review',{action,note,...version})
 setData({...data,events:[event,...data.events]});act(null);setFilter('All');select(c.id)
 }
 return <><header><div className="logo"><svg viewBox="0 0 36 36" width="34"><path fill="#94f5d5" d="M2 18 12 4h12L14 18l10 14H12z"/><path fill="#8d9eff" d="M17 18 27 4h8L25 18l10 14h-8z"/></svg>Relay</div>
 <nav>{Object.entries(nav).map(([name,Icon])=><button key={name} onClick={()=>{setPage(name);setFocus(false)}} className={page===name?'current':''}><Icon/>{name}</button>)}</nav>
 <div className="end demo"><FlaskConical/>Synthetic data</div><button className="logout" title="Sign out" aria-label="Sign out" onClick={async()=>{await post('/api/logout',{});location.reload()}}><LogOut/></button></header>
 {page==='Inbox'?<main className={'workspace '+(focus?'focus':'')}><aside><div className="tools">
 <div className="row"><h2>Dispute inbox</h2><button className={'end '+(route?'active':'')} aria-label="Filter by route" onClick={()=>toggle(!showFilter)}><SlidersHorizontal/></button></div>
 <div className="search"><Search/><input ref={search} placeholder="Search disputes" aria-label="Search disputes" value={q} onChange={e=>{query(e.target.value);list.current.scrollTop=0}}/>{q?<button aria-label="Clear search" onClick={()=>query('')}><X/></button>:<kbd>⌘ K</kbd>}</div>
 {(showFilter||route)&&<select aria-label="Proposed route" value={route} onChange={e=>setRoute(e.target.value)}><option value="">All proposed routes</option>{Object.entries(routes).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>}
 <div className="segments">{['Open','Reviewed','All'].map(t=><button key={t} onClick={()=>{setFilter(t);list.current.scrollTop=0}} className={t===filter?'on':''}>{t} {t==='Open'?pending:''}</button>)}</div></div>
 <div className="list" ref={list}>{visible.map(x=><button key={x.id} ref={el=>{if(el&&x===c&&document.activeElement!==search.current)el.scrollIntoView({block:'nearest'})}} className={'item '+(x===c?'selected':'')} onClick={()=>choose(x.id)}><Mark c={x}/><div><div className="row"><b>{merchant(x)}</b><b className="end">{cash(x.facts?.cents)}</b></div><span>{issue(x)}</span><div className="row meta">{x.id}<span className="dot"/> {closed(latest.get(x.id))?actionText[latest.get(x.id).action]:x.decision.queue==='human'?<span className="manual">Human review</span>:routes[x.decision.queue]}</div></div></button>)}
 {!visible.length&&<div className="empty">No matching disputes.</div>}</div></aside>
 {c?<Detail key={c.id} {...{c,data,events,act}} prev={ix>0} next={ix<visible.length-1} step={n=>choose(visible[ix+n].id)} back={()=>setFocus(false)}/>:<div className="empty">Choose another filter to see disputes.</div>}
 </main>:<Other {...{page,data,open}}/>}
 {action&&<Modal {...{c,action,submit}} close={()=>act(null)}/>}</>
}
createRoot(document.getElementById('root')).render(<App/>)

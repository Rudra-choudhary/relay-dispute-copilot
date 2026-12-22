// Render all 500 case views without launching a browser or calling a model.
const assert=require('node:assert/strict')
const esbuild=require('esbuild')
const React=require('react')
const {renderToStaticMarkup}=require('react-dom/server')
const {execFileSync}=require('node:child_process')
const compiled=esbuild.buildSync({entryPoints:['main.jsx'],platform:'node',packages:'external',write:false,bundle:true,loader:{'.css':'empty'}})
const mod={exports:{}}
new Function('module','exports','require',compiled.outputFiles[0].text)(mod,mod.exports,require)
const {Detail,Other,Login,Modal}=mod.exports
const data=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c','import server,json;print(json.dumps(dict(cases=list(server.cases.values()),policies=server.lib,metrics=server.metrics,events=[],runs=[],groq=True)))'],{cwd:'..',env:{...process.env,RELAY_DB:':memory:',DATABASE_URL:''},maxBuffer:4000000}))
const show=(component,props)=>renderToStaticMarkup(React.createElement(component,props))
const detail=(c,events=[])=>show(Detail,{c,data,events})
const seen=new Set()
for(const c of data.cases){
 const html=detail(c)
 assert.doesNotMatch(html,/undefined|NaN|\bnull\b|Saved Groq draft|SQLite|Match score/)
 if(c.decision.citation){
  seen.add(c.decision.citation)
  const quote=data.policies[c.decision.citation].quote
  assert.equal(html.split(quote).length,2,c.id)
 }
}
assert.equal(data.cases.length,500)
assert.equal(seen.size,13)
const d=data.cases.find(c=>c.id==='D04')
assert.match(detail(d),/Two \$21.50 charges posted at Oak Market \(T24 and T41\)/)
assert.match(detail(data.cases[4]),/second \$6.50 charge .*pending/)
assert.match(detail(data.cases[17]),/No payment was found for T99/)
assert.match(detail(d,[{action:'approve',route:'billing',note:'Done'}]),/Next open case/)
assert.match(detail({...d,live:{accepted:true,review:'ok',model:'test-model',created:new Date().toISOString()}}),/Live · Verified/)
for(const page of ['Activity','Analytics','Policies'])assert.ok(show(Other,{data,page}).includes(page))
assert.match(show(Login,{}),/Reviewer sign-in/)
assert.match(show(Modal,{c:d,action:'infer'}),/two API calls/)
console.log('500 case views, 13 policy explanations, live and completed states passed')

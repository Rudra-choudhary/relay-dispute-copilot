const key='relay.demo.reviews.v1'
export function guestHistory(){
 try{
  const list=JSON.parse(sessionStorage.getItem(key)||'[]')
  return Array.isArray(list)?list.filter(e=>e&&typeof e.cid==='string'&&typeof e.note==='string'&&Number.isInteger(e.seq)):[]
 }catch{return []}
}
export function saveGuestHistory(events){
 try{sessionStorage.setItem(key,JSON.stringify(events))}catch{/* Memory only when storage is blocked. */}
}
export function guestEvent(c,action,note,events){
 if(!['approve','reject','reopen'].includes(action))throw Error('Unknown action.')
 if(action==='reject'&&!note.trim())throw Error('Include a reason for rejection.')
 return {seq:(events[0]?.seq||0)+1,cid:c.id,action,note:note.trim(),
         route:action==='approve'?c.decision.queue:action==='reject'?'human':'open',
         created:new Date().toISOString()}
}

export const cash=n=>n==null?'—':(n/100).toLocaleString('en-US',{style:'currency',currency:'USD'})
export const titles={
 A1:'Unrecognized charge',A2:'Verified payment disputed',A3:'Unrecognized pending charge',
 B1:'Two posted charges',B2:'Pending duplicate',B3:'No matching charge',B4:'Receipt mismatch',B5:'Matching receipt',
 F1:'Overdue delivery',F2:'Delivery in progress',F3:'Delivery disputed',F4:'Overdue refund',F5:'Refund in progress'
}
export function explain(c){
 const f=c.facts, d=c.decision
 if(!f)return 'No payment was found for '+c.transaction+'. Ask the customer to confirm the transaction ID.'
 const money=cash(f.cents), receipt=cash(f.receipt_cents)
 const age=f.refund_days===0?'today':f.refund_days===1?'yesterday':f.refund_days+' days ago'
 const byPolicy={
  A1:'The customer disputes the '+money+' charge at '+f.merchant+'. It posted without authentication.',
  A2:'The '+money+' payment was verified, but the customer does not recognize it. Check who authorized it.',
  A3:'The customer does not recognize this pending '+money+' payment. Check account access now.',
  B1:'Two '+money+' charges posted at '+f.merchant+' ('+f.id+' and '+f.match_id+'). Check whether they were for the same purchase.',
  B2:'Only '+f.id+' has posted. The second '+money+' charge ('+f.match_id+') is pending and may drop off.',
  B3:'Only one '+money+' charge was found at '+f.merchant+'. Ask for the second transaction ID.',
  B4:'The posted charge is '+money+', but the receipt shows '+receipt+'. The difference is '+cash(Math.abs(f.cents-f.receipt_cents))+'.',
  B5:'The receipt and the posted charge both show '+money+'. Confirm the price the customer expected.',
  F1:'The delivery date has passed. Check with '+f.merchant+' about the missing shipment.',
  F2:'The order is still in transit and within the delivery window. Check again after the promised date.',
  F3:'The carrier marked the order as delivered, but the customer reports it missing. Check the delivery record.',
  F4:'The refund was confirmed '+age+' and is still missing. The seven-day waiting period has passed.',
  F5:'The refund was confirmed '+age+'. Check again in '+(7-f.refund_days)+(f.refund_days===6?' day.':' days.')
 }
 if(d.citation&&byPolicy[d.citation])return byPolicy[d.citation]
 if(d.reason==='missing or conflicting evidence'){
  const fields={access:'authentication status',delivery:'shipping status',amount:'receipt amount',refund:'refund date',duplicate:'second charge'}
  const needed=fields[c.topics[0]]
  if(needed)return 'Confirm the '+needed+' for '+f.id+' before choosing a route.'
 }
 return ({
 'review required':'The live checks did not confirm the suggested route. A reviewer should check the payment and claim together.',
 'multiple issues':'The customer raised more than one issue. Review each separately before routing.',
 'compound complaint':'Check whether this complaint needs more than one investigation.',
 'topic mismatch':'The closest policy covers a different issue. Confirm what the customer is disputing.',
 'no lexical support':'Ask the customer what went wrong with this payment.',
 'low confidence':'There is no clear policy match. Confirm the issue with the customer.'
 })[d.reason]||'Check the payment details before choosing a route.'
}

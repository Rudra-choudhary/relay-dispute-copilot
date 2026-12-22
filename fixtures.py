"""Extend the frozen 100 cases with balanced, reproducible scenario variations."""
import random,csv
from copilot import ROOT,rows

TEXT={
'A':["That purchase wasn't mine","I don't recall shopping here","Someone else used my account","I never authorized that debit","This merchant is unfamiliar","I think this was fraud","No one had permission to use my card","I didn't make the payment","I see an unrecognized card charge","I suspect my card was stolen"],
'B':["I paid once but see two debits","The cashier billed me twice","This is a duplicate charge","There are two entries for one sale","Why was I double billed?","One purchase shows up two times","There is a second charge for the same thing","The same amount came out twice","My single order appears twice","I see a repeated debit"],
'C':["The price looks wrong","They took more than I agreed","The total is incorrect","The amount is too high","I was overcharged","The debit exceeds my invoice","The receipt says less","The shop billed too much","They charged more than quoted","The sum on my statement looks inflated"],
'D':["The parcel never came","My delivery is missing","Still waiting for the goods","The package hasn't shown up","Where is my order?","My shipment hasn't arrived","Nothing reached my doorstep","The box didn't turn up","I haven't received the item","When will they deliver my purchase?"],
'F':["I'm still owed a refund","I sent it back but got no money","The credit isn't showing","My reimbursement hasn't cleared","Where is the reversal?","The promised funds never came back","Still waiting for my money back","I returned it without getting paid back","No refund has arrived","The store promised a credit"],
'U':["Something seems odd","Can you look into this?","I need help","What happened here?","I have a concern","Could you check this?","Please explain","I have a question","I'm confused","I want to raise a dispute"]}
SPEC={'A1':'A','A2':'A','A3':'A','B1':'B','B2':'B','B3':'B','B4':'C','B5':'C','F1':'D','F2':'D','F3':'D','F4':'F','F5':'F',
      'A1 A2':'A','B4 B5':'C','F1 F2 F3':'D','F4 F5':'F','absent':'B','':'U','multi':'X'}
ROUTES={'A1':'security','B1':'billing','B2':'monitor','B4':'billing','F1':'orders','F2':'monitor','F4':'credits','F5':'monitor'}
PAIRS=[('A1 B1','AB'),('B3 F1','BD'),('B4 F4','CF'),('A2 B5','AC'),('F2 F5','DF')]
CONTEXT=['Please check this payment','On my latest statement','I contacted support yesterday','For this transaction','I need help with this','Following up today','Regarding this debit','I noticed this today','Looking at my account','Can you investigate?']


def build():
    rng=random.Random(876)
    cases,labels,tx=[rows('lab/'+s) for s in ['cases','labels','transactions']]
    merchants=sorted({r['merchant'] for r in tx})
    pool=[(p,t,i) for p,t in SPEC.items() for i in range(20)]
    rng.shuffle(pool)
    used={x['claim'] for x in cases}
    for n,(p,t,i) in enumerate(pool,101):
        cid,tid=f'D{n}',f'S{n}'
        if t=='X':p,t=PAIRS[i%5]
        while True:
            text=rng.choice(CONTEXT)+' — '+' and '.join(rng.choice(TEXT[k]) for k in t)
            if text not in used:break
        used.add(text)
        cases.append(dict(id=cid,transaction=tid,claim=text))
        absent=p=='absent'
        if absent:p='B1 B2 B3'
        cite=p if len(p)==2 else ''
        amount=rng.randint(650,50000)
        x=dict(id=tid,merchant=rng.choice(merchants),cents=amount,status='pending' if p=='A3' else 'posted',
               auth='verified',match_id='',receipt_cents=amount,shipping='',refund_days='')
        if 'A1' in p:x['auth']='none'
        if p=='A1 A2':x['auth']=''
        if 'B4' in p:x['receipt_cents']=amount-500
        if p=='B4 B5':x['receipt_cents']=''
        if 'D' in t and p!='F1 F2 F3':
            x['shipping']=next(v for k,v in [('F1','overdue'),('F2','in_transit'),('F3','delivered')] if k in p)
        if 'F' in t and p!='F4 F5':x['refund_days']=rng.choice([7,8,15,20]) if 'F4' in p else i%7
        peer='none'
        if not absent:
            if 'B1' in p or 'B2' in p:
                peer='pending' if 'B2' in p else 'posted'
                x['match_id']='P'+tid
                tx.append(dict(x,id=x['match_id'],match_id='',status=peer))
            tx.append(x)
        labels.append(dict(id=cid,lookup=tid,merchant='' if absent else x['merchant'],cents='' if absent else amount,
                           status='' if absent else x['status'],peer='' if absent else peer,passages=p,citation=cite,
                           queue=ROUTES.get(p,'human')))
    for name,data in [('cases',cases),('labels',labels),('transactions',tx)]:
        with (ROOT/'phase3'/(name+'.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=data[0].keys())
            w.writeheader()
            w.writerows(data)


if __name__=='__main__':build()

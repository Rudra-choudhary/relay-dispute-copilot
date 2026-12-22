"""Reproduce all Phase 3 evaluation tables without a model or network."""
import csv,json
from collections import Counter
from hybrid import OUT,ROOT,load_policy,rows,rank,recommend,review_saved,database,lookup_transaction
from evaluate import tool_score

METHODS=['keyword','semantic','hybrid','reranked']


def total(items,condition,eligible=lambda r:True):
    subset=[r for r in items if eligible(r)]
    return [sum(bool(condition(x)) for x in subset),len(subset)]


def retrieval(items,key='passages'):
    report={}
    for m in METHODS:
        eligible=[x for x in items if x[key]]
        report[m]=dict(recall=[sum(len(set(r[key].split())&set(r[m])) for r in eligible),
                               sum(len(r[key].split()) for r in eligible)],
                       hit=total(eligible,lambda r:set(r[key].split())&set(r[m])),
                       first=total(eligible,lambda r:r[m] and r[m][0] in r[key].split()))
    return report


def routing(items,mode):
    return dict(accuracy=total(items,lambda x:x[mode]==x['expected']),
        human_recall=total(items,lambda x:x[mode]=='human',lambda x:x['expected']=='human'),
        referrals=total(items,lambda x:x[mode]=='human'),
        precision=total(items,lambda x:x[mode+'_cite']==x['gold'],lambda x:x[mode+'_cite']),
        citation_recall=total(items,lambda x:x[mode+'_cite']==x['gold'],lambda x:x['gold']),
        unsupported=total(items,lambda x:x[mode+'_cite'] and x[mode+'_cite']!=x['gold']))


def evaluate():
    db=database('phase3/transactions')
    lib=load_policy()
    index=json.loads((OUT/'index.json').read_text())
    public=json.loads((OUT/'public.json').read_text())
    previous={x['case']:x for x in rows('lab/hosted-decisions')}
    labels={x['id']:x for x in rows('phase3/labels')}
    data=[]
    for case in rows('phase3/cases'):
        cid=case['id']
        r=index[cid]
        facts=lookup_transaction(db,case['transaction'])
        assert r['case']==case and r['facts']==facts
        prediction=rank(case['claim'],facts,lib,r['cos'])
        assert all(v==r[k] for k,v in prediction.items()),'Rebuild index after changes'
        d=dict(id=cid,claim=case['claim'],**prediction)
        for mode in ['initial','guarded']:
            result=recommend(r,lib,mode=='guarded')
            d[mode]=result['queue']
            d[mode+'_cite']=result['citation']
            d[mode+'_reason']=result['reason']
        if cid in previous:
            old=previous[cid]
            d['saved'],d['saved_cite']=old['final'],old['released_citation']
            d['replay'],d['replay_cite']=review_saved(r,old,lib)
        g=labels[cid]
        tool=dict(name='lookup_transaction',arguments=dict(transaction_id=case['transaction']),result=facts)
        d.update(expected=g['queue'],gold=g['citation'],passages=g['passages'],sql=tool_score(tool,g))
        data.append(d)
    assert len(data)==len(labels)==len(index)==500 and len(public)==len({p['row'] for p in public})==100
    summary={}
    for name,subset in [('all',data),('original',data[:100]),('added',data[100:])]:
        summary[name]=dict(retrieval=retrieval(subset),sql=total(subset,lambda x:x['sql']),
          routing={m:routing(subset,m) for m in (['initial','guarded','saved','replay'] if name=='original'
                                                else ['initial','guarded'])},
          gates=Counter(x['guarded_reason'] for x in subset))
    summary['public']=dict(retrieval=retrieval(public,'expected'),families=Counter(x['expected'] for x in public),
                          missing=total(public,lambda x:x['gate']=='missing transaction'))
    return summary,data


if __name__=='__main__':
    summary,data=evaluate()
    (OUT/'metrics.json').write_text(json.dumps(summary,indent=2))
    with (OUT/'decisions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=data[0].keys())
        writer.writeheader()
        for r in data:writer.writerow({k:' '.join(v) if isinstance(v,list) else v for k,v in r.items()})
    payload=json.dumps(dict(summary=summary,rows=data)).replace('<',r'\u003c')
    if (OUT/'layout.html').exists():
        (ROOT/'retrieval-report.html').write_text((OUT/'layout.html').read_text().replace('/*DATA*/',payload))
    for name,s in summary.items():
        print(name,s.get('routing',s.get('families')))

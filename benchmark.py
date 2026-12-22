"""Score saved model outputs without an API call."""
from agents import LAB, ROOT, finish, parse, rows, load_policy, json
from evaluate import tool_score
from statistics import mean
import argparse

MODES=['plain','rag','review']


def metrics(results,mode,priced):
    totals={}
    times=[]
    costs=[]
    def rate(name,yes,eligible=True):
        a,b=totals.get(name,[0,0])
        totals[name]=[a+int(bool(yes and eligible)),b+int(bool(eligible))]
    for r in results:
        g=r['gold']
        d=r['plain' if mode=='plain' else 'rag']
        q=r['final'] if mode=='review' else d['queue']
        released=mode!='review' or (r['review']['decision']=='ok' and r['verified'])
        cite=d['citation'] if released else None
        hits=[] if mode=='plain' else r['hits']
        facts=r['tool']['result'] or {}
        expected=set(g['passages'].split())
        for i in expected:rate('Passage recall @3',i in hits[:3])
        correct=cite==g['citation'] and cite in hits
        rate('Citation precision',correct,cite)
        rate('Citation recall',correct,g['citation'])
        rate('Routing accuracy',q==g['queue'])
        rate('Escalation rate',q=='human')
        rate('Human recall',q=='human',g['queue']=='human')
        rate('Human precision',g['queue']=='human',q=='human')
        rate('SQL tool accuracy',r['sql_ok'])
        wrong_fact=d['fact']!='-' and d['fact'] not in {
            f'{k}={v}' for k,v in facts.items() if v is not None}
        rate('Unsupported claims',released and (wrong_fact or (cite and not correct)))
        rate('Format failures',d['invalid'] or (mode=='review' and r['review']['decision']=='invalid'))
        calls=[d]+([r['review']] if mode=='review' else [])
        times.append(sum(c['seconds'] for c in calls)+r['sql_s']+(r['retrieval_s'] if mode!='plain' else 0))
        costs.append(sum(.15*c['input_tokens']+.60*c['output_tokens'] for c in calls)/1e6)
    totals['Mean batch wait (s)']=round(mean(times),3)
    totals['Est. USD per case']=round(mean(costs),7) if priced else None
    return totals


def build(path):
    run=json.loads(path.read_text())
    gold={x['id']:x for x in rows('lab/labels')}
    library=load_policy()
    results=run['results']
    assert [r['case'] for r in results]==rows('lab/cases')[:len(results)]
    for r in results:
        for key in MODES:
            r[key].update(parse(r[key]['raw'],r['case']['id'],key))
        finish(r,library)
        g=gold[r['case']['id']]
        r['gold']=g
        r["sql_ok"]=bool(tool_score(r["tool"],g))
    run['summary']={name:{m:metrics(sub,m,run['model']=='openai/gpt-oss-120b' and not run['local'])
                            for m in MODES} for name,sub in
                    [('All',results),('New',results[20:]),('Original',results[:20])] if sub}
    run['policies']=library
    if (LAB/'public.json').exists():
        a=json.loads((LAB/'public.json').read_text())['results']
        run['public']=dict(total=len(a),hits=sum(x['relevant'] for x in a),
                           parsed=sum(x['parsed'] for x in a),human=sum(x['final']=='human' for x in a))
    return run


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--local',action='store_true')
    args=parser.parse_args()
    name='local' if args.local else 'hosted'
    report=build(LAB/(name+'.json'))
    import csv
    with (LAB/(name+'-decisions.csv')).open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['case','expected','no_rag','rag','review_decision','evidence_ok','final',
                         'expected_citation','draft_citation','released_citation','retrieved','sql_ok'])
        for r in report['results']:
            released=r['verified'] and r['review']['decision']=='ok'
            writer.writerow([r['case']['id'],r['gold']['queue'],r['plain']['queue'],r['rag']['queue'],
                r['review']['decision'],r['verified'],r['final'],r['gold']['citation'],r['rag']['citation'],
                r['rag']['citation'] if released else '', ' '.join(r['hits']),r['sql_ok']])
    (LAB/(name+'-metrics.json')).write_text(json.dumps(report['summary'],indent=2))
    html=(LAB/'layout.html').read_text().replace('/*DATA*/',json.dumps(report).replace('<',r'\u003c'))
    (ROOT/(name+'-report.html')).write_text(html)
    for split,tab in report['summary'].items():
        print(split)
        for k in tab['plain']:
            print(k,*[tab[m][k] for m in MODES])

"""Local embeddings, hybrid retrieval and evidence gate."""
import json,math,re,urllib.request
from copilot import ROOT,load_policy,rows,database,retrieve,checks,lookup_transaction,tokens

OUT=ROOT/'phase3'
FAMILIES={'access':'A1 A2 A3','duplicate':'B1 B2 B3','amount':'B4 B5','delivery':'F1 F2 F3','refund':'F4 F5'}
FAMILY={i:k for k,v in FAMILIES.items() for i in v.split()}
SIGNALS={
'access':r"unauthori[sz]ed|unrecognized|unfamiliar|fraud|stolen|without (my )?permission|not (make|authori[sz]e)|didn't (make|approve|authori[sz]e|recognize)|wasn't mine|someone (else )?used|never (made|authorized)",
'duplicate':r'duplicate|twice|double|repeated|two (entries|identical|charges|times|debits)|second charge',
'amount':r'overcharg|incorrect|wrong amount|price|total|too (high|much)|more than|receipt|higher than|exceeds|inflated',
'delivery':r'parcel|delivery|deliver(ed)? |shipment|package|never arrived|goods|doorstep|box|received the item|where is my order',
'refund':r'refund|credit|reversal|reimburs|returned|money back|funds never|sent it back'}
THRESHOLD=.62


def embed(texts):
    vectors=[]
    for start in range(0,len(texts),24):
        block=texts[start:start+24]
        req=urllib.request.Request('http://127.0.0.1:11434/api/embed',
            json.dumps(dict(model='nomic-embed-text',input=block)).encode(),{'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=120) as resp:arr=json.load(resp)['embeddings']
        if len(arr)!=len(block):raise ValueError('Embedding count mismatch')
        for v in arr:
            norm=math.sqrt(sum(x*x for x in v))
            vectors.append([x/norm for x in v])
    return vectors


def similarities(lib,texts):
    docs=embed(['search_document: '+p['terms']+'. '+p['quote'] for p in lib.values()])
    queries=embed(['search_query: '+t for t in texts])
    return [dict(zip(lib,[round(sum(x*y for x,y in zip(q,d)),6) for d in docs])) for q in queries]


def rank(text,facts,lib,cos):
    lex=retrieve(text,facts,lib)
    dense=sorted(lib,key=cos.get,reverse=True)[:3]
    cues={k for k,pat in SIGNALS.items() if re.search(pat,text.lower())}
    def blend(i):
        words=tokens(lib[i]['terms'])&tokens(text)
        return cos[i]+.18*(FAMILY[i] in cues)+.035*min(len(words),3)
    mixed=sorted(lib,key=blend,reverse=True)
    def rerank(i):
        evidence=checks(lib[i],facts)
        return blend(i)+.06*evidence.count(True)-.65*evidence.count(False)
    hits=sorted(lib,key=rerank,reverse=True)[:3]
    if len(cues)>1:
        primary=[next(i for i in hits_all if FAMILY[i]==topic) for topic in sorted(cues)
                 for hits_all in [sorted(lib,key=rerank,reverse=True)]]
        hits=list(dict.fromkeys(primary+hits))[:3]
    top=hits[0]
    gap=blend(top)-max(blend(i) for i in lib if FAMILY[i]!=FAMILY[top])
    confidence=round(max(0,min(1,cos[top]+.12*(FAMILY[top] in cues)+.5*min(.2,gap))),3)
    if not facts:reason='missing transaction'
    elif len(cues)>1:reason='multiple issues'
    elif cues and FAMILY[top] not in cues:reason='topic mismatch'
    elif confidence<THRESHOLD:reason='low confidence'
    elif not all(checks(lib[top],facts)):reason='missing or conflicting evidence'
    else:reason='supported'
    return dict(keyword=lex,semantic=dense,hybrid=mixed[:3],reranked=hits,cues=sorted(cues),
                confidence=confidence,gate=reason)


def index():
    lib=load_policy()
    cases=rows('phase3/cases')
    db=database('phase3/transactions')
    sims=similarities(lib,[c['claim'] for c in cases])
    result={}
    for c,cos in zip(cases,sims):
        facts=lookup_transaction(db,c['transaction'])
        result[c['id']]=dict(case=c,facts=facts,cos=cos,**rank(c['claim'],facts,lib,cos))
    (OUT/'index.json').write_text(json.dumps(result,indent=1))


if __name__=='__main__':index()


def guard(text,prediction):
    """Second-pass escalation. Never upgrade an unsupported draft."""
    if prediction['gate']!='supported':
        return prediction['gate']
    clauses=[c for c in re.split(r'\b(?:and|plus|also|as well as)\b|[;]',text.lower())
             if len(tokens(c))>=3]
    if len(clauses)>1:
        return 'compound complaint'
    if not prediction['cues'] and not prediction['keyword']:
        return 'no lexical support'
    return 'supported'


def recommend(record,lib,strict=True):
    gate=guard(record['case']['claim'],record) if strict else record['gate']
    i=record['reranked'][0] if gate=='supported' else ''
    return dict(queue=lib[i]['queue'] if i else 'human',citation=i,reason=gate)


def review_saved(record,release,lib):
    """An existing approval can be vetoed but never added by the gate."""
    candidate=recommend(record,lib)
    i=release['released_citation']
    if i and candidate['citation']==i and candidate['queue']==release['final']:
        return release['final'],i
    return 'human',''

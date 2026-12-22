"""Authenticated workspace for synthetic disputes only."""
from contextlib import closing
from datetime import datetime,timezone
import json,os,sqlite3
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel,Field
from copilot import ROOT,load_policy,database,lookup_transaction,rows
from hybrid import OUT,recommend,rank,FAMILY

STATIC=ROOT/'app/static'
DB=Path(os.getenv('RELAY_DB',ROOT/'reviews.sqlite3'))
app=FastAPI(title='Relay • Synthetic disputes')
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver']+[h for h in [os.getenv('RENDER_EXTERNAL_HOSTNAME'),os.getenv('RELAY_HOST')] if h])
app.mount('/static',StaticFiles(directory=STATIC),name='static')
lib=load_policy()
archive={r['case']['id']:r for r in json.loads((ROOT/'lab/hosted.json').read_text())['results']}
metrics=json.loads((OUT/'metrics.json').read_text())


def catalog():
    cache=json.loads((OUT/'index.json').read_text())
    result={}
    with closing(database('phase3/transactions')) as db:
        for case in rows('phase3/cases'):
            cid=case['id']
            facts=lookup_transaction(db,case['transaction'])
            assert cache[cid]['case']==case
            pred=rank(case['claim'],facts,lib,cache[cid]['cos'])
            decision=recommend(dict(case=case,**pred),lib)
            past=archive.get(cid)
            result[cid]=dict(**case,facts=facts,decision=decision,confidence=pred['confidence'],
                topics=pred['cues'],hits=pred['reranked'],
                saved=dict(note=past['rag']['note'],review=past['review']['decision'],
                    final=past['final']) if past else None,
                related=lookup_transaction(db,facts['match_id']) if facts and facts['match_id'] else None)
    return result


cases=catalog()


from fastapi import Request,Depends
from fastapi.responses import JSONResponse
import access,agents,storage,live,time,threading
from collections import deque

agents.config()
if access.CLOUD:
    if len(os.getenv('RELAY_PASSWORD','').strip())<15:
        raise RuntimeError('Set RELAY_PASSWORD to at least 15 characters in the host environment.')
    if not os.getenv('DATABASE_URL') and not os.getenv('RELAY_DB'):
        raise RuntimeError('Persistent review storage must be configured.')

storage.initialize(DB)
inflight=threading.Lock()
usage=deque()


@app.middleware('http')
async def boundaries(request:Request,call_next):
    if request.method=='POST':
        origin=request.headers.get('origin')
        expected=('https://' if access.CLOUD else 'http://')+request.headers['host']
        if (origin and origin!=expected) or request.headers.get('content-type','').split(';')[0]!='application/json':
            return JSONResponse({'detail':'Invalid request origin or format.'},status_code=403)
    response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
        'X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'})
    return response


@app.get('/')
def home():
    return FileResponse(STATIC/'index.html')


@app.get('/healthz')
def health():
    with storage.connect(DB) as con:con.execute('SELECT 1')
    return {'ok':True}


def demo_enabled():
    return os.getenv('RELAY_PUBLIC_DEMO','1')=='1'


@app.get('/api/demo')
def demo():
    if not demo_enabled():
        raise HTTPException(403,'Demo disabled.')
    # Only synthetic fixtures and public benchmark data. No calls to the review store.
    return dict(cases=list(cases.values()),policies=lib,metrics=metrics,
                guest=True,events=[],runs=[],groq=False)


@app.get('/api/session')
def session(request:Request):
    return dict(authenticated=access.signed_in(request),setup=access.setup_needed(),demo=demo_enabled())


app.post('/api/login')(access.login)
app.post('/api/logout')(access.logout)
protected=[Depends(access.require)]


def current(con,cid):
    event=con.execute('SELECT * FROM events WHERE cid=? ORDER BY seq DESC LIMIT 1',(cid,)).fetchone()
    run=con.execute('SELECT * FROM runs WHERE cid=? ORDER BY seq DESC LIMIT 1',(cid,)).fetchone()
    return event,run


def decoded(row):
    return dict(seq=row['seq'],cid=row['cid'],**json.loads(row['payload']))


@app.get('/api/workspace',dependencies=protected)
def workspace():
    with storage.connect(DB) as con:
        events=[dict(r) for r in con.execute('SELECT * FROM events ORDER BY seq DESC')]
        runs=[decoded(r) for r in con.execute('SELECT * FROM runs ORDER BY seq DESC')]
    return dict(cases=list(cases.values()),events=events,policies=lib,metrics=metrics,
                runs=runs,groq=bool(os.getenv('GROQ_API_KEY')))


class Version(BaseModel):
    version:int=Field(ge=0)
    run:int=Field(default=0,ge=0)


class Review(Version):
    action:Literal['approve','reject','reopen']
    note:str=Field(default='',max_length=1000)


def validate(con,cid,data,reopen=False):
    if cid not in cases:raise HTTPException(404,'Unknown dispute')
    last,run=current(con,cid)
    closed=bool(last and last['action']!='reopen')
    if data.version!=(last['seq'] if last else 0) or data.run!=(run['seq'] if run else 0) or closed!=reopen:
        raise HTTPException(409,'This case changed. Refresh before reviewing it again.')
    return decoded(run)['decision'] if run else cases[cid]['decision']


@app.post('/api/cases/{cid}/infer',dependencies=protected)
def inference(cid:str,data:Version):
    if not os.getenv('GROQ_API_KEY'):raise HTTPException(503,'Groq is not configured.')
    if not inflight.acquire(False):raise HTTPException(429,'A model request is already running.')
    try:
        with storage.connect(DB) as con:validate(con,cid,data)
        now=time.monotonic()
        while usage and usage[0]<now-60:usage.popleft()
        if len(usage)>=5:raise HTTPException(429,'Wait a minute before running Groq again.')
        usage.append(now)
        try:result=live.infer(cases[cid],lib)
        except Exception:
            raise HTTPException(502,'Groq was unavailable. The prior recommendation is unchanged.') from None
        with storage.connect(DB,True) as con:
            validate(con,cid,data)
            row=con.execute('INSERT INTO runs(cid,payload) VALUES(?,?) RETURNING *',(cid,json.dumps(result))).fetchone()
            return decoded(row)
    finally:inflight.release()


@app.post('/api/cases/{cid}/review',dependencies=protected)
def review(cid:str,data:Review):
    if data.action=='reject' and not data.note.strip():raise HTTPException(422,'Add a reason for rejecting the recommendation.')
    with storage.connect(DB,True) as con:
        decision=validate(con,cid,data,data.action=='reopen')
        route=decision['queue'] if data.action=='approve' else ('human' if data.action=='reject' else 'open')
        return dict(con.execute('INSERT INTO events(cid,action,note,route,created) VALUES(?,?,?,?,?) RETURNING *',
            (cid,data.action,data.note.strip(),route,datetime.now(timezone.utc).isoformat())).fetchone())


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='0.0.0.0' if access.CLOUD else '127.0.0.1',port=int(os.getenv('PORT','8765')))

"""Single-reviewer access for a single-process demonstration."""
from collections import deque
from hashlib import scrypt
import os,secrets,threading,time
from fastapi import HTTPException,Request,Response
from pydantic import BaseModel,Field
from copilot import ROOT

CLOUD=bool(os.getenv('RENDER') or os.getenv('RELAY_CLOUD'))
LOCAL_FILE=ROOT/'.reviewer'
TTL=8*3600
sessions={}
lock=threading.Lock()
attempts=deque()
COOKIE='relay_session'


class Login(BaseModel):
    password:str=Field(min_length=1,max_length=256)
    create:bool=False


def setup_needed():
    return not CLOUD and not LOCAL_FILE.exists() and not os.getenv('RELAY_PASSWORD')


def digest(password,salt):
    return scrypt(password.encode(),salt=salt,n=2**15,r=8,p=3,maxmem=128*1024*1024)


def login(body:Login,response:Response):
    with lock:
        now=time.monotonic()
        while attempts and attempts[0]<now-60:attempts.popleft()
        if len(attempts)>=8:raise HTTPException(429,'Wait one minute before retrying.')
        attempts.append(now)
        secret=os.getenv('RELAY_PASSWORD')
        if body.create:
            if not setup_needed():raise HTTPException(409,'Account already configured.')
            if len(body.password.strip())<15:raise HTTPException(400,'Use at least 15 characters.')
            salt=secrets.token_bytes(16)
            with os.fdopen(os.open(LOCAL_FILE,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
                f.write(salt+digest(body.password,salt))
            valid=True
        elif secret:
            valid=secrets.compare_digest(secret.encode(),body.password.encode())
        elif not CLOUD and LOCAL_FILE.is_file():
            stored=LOCAL_FILE.read_bytes()
            valid=secrets.compare_digest(stored[16:],digest(body.password,stored[:16]))
        else:
            valid=False
        if not valid:raise HTTPException(401,'Sign-in failed.')
        attempts.clear()
        token=secrets.token_urlsafe(32)
        for key in list(sessions):
            if sessions[key]<=now:sessions.pop(key,None)
        sessions[token]=now+TTL
        response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,secure=CLOUD,samesite='strict')
    return {'ok':True}


def signed_in(request:Request):
    return sessions.get(request.cookies.get(COOKIE),0)>time.monotonic()


def require(request:Request):
    if not signed_in(request):raise HTTPException(401,'Sign in to continue.')


def logout(request:Request,response:Response):
    with lock:sessions.pop(request.cookies.get(COOKIE),None)
    response.delete_cookie(COOKIE,secure=CLOUD,samesite='strict',httponly=True)
    return {'ok':True}

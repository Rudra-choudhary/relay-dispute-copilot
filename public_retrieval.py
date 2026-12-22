import sys,json,urllib.request
from public_check import URL,samples
from hybrid import load_policy,similarities,rank,OUT


def main():
    if len(sys.argv)>1:
        data=open(sys.argv[1],'rb').read(25000000)
    else:
        request=urllib.request.Request(URL,headers={'Range':'bytes=0-24999999'})
        data=urllib.request.urlopen(request,timeout=90).read(25000000)
    selected=list(samples(data))[:100]
    assert len(selected)==100
    lib=load_policy()
    scores=similarities(lib,[t for _,_,t in selected])
    results=[]
    for (n,label,t),cos in zip(selected,scores):
        prediction=rank(t,None,lib,cos)
        results.append(dict(row=n,expected='A1 A2 A3' if label=='A' else label,**prediction))
    (OUT/'public.json').write_text(json.dumps(results,indent=1))


if __name__=='__main__':main()

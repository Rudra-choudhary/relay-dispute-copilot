"""Keep public narratives in memory, outside any hosted path."""
import csv,io,sys,re
from agents import *

URL='https://huggingface.co/datasets/Johnade/consumer_complaints_cfpb/resolve/dc9cf40b2d057a58f9168ce00106eefbed309f75/test_consumer_complaints.csv'
TOPICS={'Card was charged for something you did not purchase with the card':'A',
        'Overcharged for something you did purchase with the card':'B4 B5'}


def samples(data):
    reader=csv.DictReader(io.StringIO(data.decode('utf8','ignore')))
    for n,item in enumerate(reader,1):
        topic=TOPICS.get(item['subissue'])
        if topic:
            text=re.sub(r'\s+',' ',item['consumer_complaint_narrative']).strip()
            text=re.sub(r'\S+@\S+|\d+', '[redacted]',text)
            yield n,topic,text[:600]


if __name__=='__main__':
    if len(sys.argv)>1:
        data=open(sys.argv[1],'rb').read(4000000)
    else:
        request=urllib.request.Request(URL,headers={'Range':'bytes=0-3999999'})
        data=urllib.request.urlopen(request,timeout=60).read(4000000)
    selected=list(samples(data))[:20]
    assert len(selected)==20
    db=database('lab/transactions')
    lib=load_policy()
    output=[]
    for j in range(0,20,5):
        part=selected[j:j+5]
        batch=[prepare(db,dict(id=f'D{n}',transaction=f'absent-{n}',claim=text),lib)
               for n,topic,text in part]
        for mode in ['rag','review']:
            text,_,_,_=chat(prompt_for(batch,lib,mode),True,'qwen3.5:9b')
            for r in batch:r[mode]=parse(text,r['case']['id'],mode)
        for r,(n,topic,_) in zip(batch,part):
            assert r['tool']['result'] is None
            d=r['rag']
            output.append(dict(row=n,topic=topic,hits=r['hits'],
                relevant=any(i.startswith('A') if topic=='A' else i in topic.split() for i in r['hits']),
                parsed=not d['invalid'],draft=d['queue'] if not d['invalid'] else None,
                attempted_citation=bool(d['citation']),review=r['review']['decision'],
                final='human' if not supported(r,d,lib) else d['queue']))
        print(len(output),flush=True)
    (LAB/'public.json').write_text(json.dumps(dict(source=URL,model='qwen3.5:9b',results=output),indent=2))

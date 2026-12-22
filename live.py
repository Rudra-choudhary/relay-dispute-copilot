"""On-demand synthetic triage. No reviewer notes or labels enter this module."""
import os
from datetime import datetime,timezone
import agents
from copilot import database,lookup_transaction
from contextlib import closing


def infer(case,lib):
    model=os.getenv('GROQ_MODEL','openai/gpt-oss-120b')
    if not os.getenv('GROQ_API_KEY'):
        raise RuntimeError('Groq unavailable')
    with closing(database('phase3/transactions')) as db:
        facts=lookup_transaction(db,case['transaction'])
    row=dict(case={k:case[k] for k in ('id','claim','transaction')},hits=case['hits'],tool=dict(
        name='lookup_transaction',arguments={'transaction_id':case['transaction']},result=facts))
    tokens=0
    elapsed=0
    for mode in ('rag','review'):
        prompt=agents.prompt_for([row],lib,mode)
        result,t,inp,out=agents.chat(prompt,False,model,attempts=1,timeout=45)
        row[mode]=agents.parse(result,case['id'],mode)
        tokens+=inp+out
        elapsed+=t
    draft=row['rag']
    verdict=row['review']['decision']
    offline=case['decision']
    accepted=(not draft['invalid'] and verdict=='ok' and agents.supported(row,draft,lib)
              and draft['citation']==offline['citation'] and draft['queue']==offline['queue'])
    decision=offline if accepted else dict(queue='human',citation='',reason='review required')
    return dict(model=model,created=datetime.now(timezone.utc).isoformat(),tokens=tokens,seconds=round(elapsed,2),
                proposed=draft['queue'],citation=draft['citation'],fact=draft['fact'],review=verdict,
                accepted=accepted,decision=decision)

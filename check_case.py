"""Inspect a saved synthetic case or embed a custom mock complaint locally."""
import argparse,json
from hybrid import OUT,rank,similarities,recommend,load_policy,database,lookup_transaction


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('case',nargs='?',default='D54')
    parser.add_argument('--claim',help='Custom synthetic text. Requires local Nomic embeddings.')
    parser.add_argument('--transaction')
    args=parser.parse_args()
    lib=load_policy()
    if bool(args.claim)!=bool(args.transaction):parser.error('Specify both --claim and --transaction')
    if args.claim:
        facts=lookup_transaction(database('phase3/transactions'),args.transaction)
        prediction=rank(args.claim,facts,lib,similarities(lib,[args.claim])[0])
        record=dict(case=dict(claim=args.claim,transaction=args.transaction),facts=facts,**prediction)
    else:
        record=json.loads((OUT/'index.json').read_text()).get(args.case)
        if not record:parser.error('Unknown synthetic case')
    decision=recommend(record,lib)
    print(json.dumps(dict(case=record['case'],transaction=record['facts'],signals=record['cues'],
          confidence=record['confidence'],decision=decision,
          passages={i:lib[i] for i in record['reranked']}),indent=2))


if __name__=='__main__':main()

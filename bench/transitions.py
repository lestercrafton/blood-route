"""Compare local coverage and escalation destinations on previous evaluation rows."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from consensus_eval import ROOT, classify
from run import datasets, predict, require

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=ROOT/'bench/data')
    p.add_argument('--check',type=Path)
    args=p.parse_args()
    args.fetch=args.validation_only=False
    out=[]
    for dataset,split,training,queries in datasets(args):
        if split!='test':
            continue
        texts=[q for q,_ in queries]
        _,old=predict(ROOT/'cli/blood-route',dataset,training,texts,'phrase')
        current=classify(dataset,training,texts)
        moves=Counter()
        wrong=[]
        for i,((a,prior),(b,reason,now),(_,gold)) in enumerate(zip(old,current,queries,strict=True)):
            moves[a+' to '+b]+=1
            if a=='local' and prior!=gold:
                wrong.append(dict(row=i,truth=gold,prior=prior,new_route=b,reason=reason,proposed=now))
        out.append(dict(dataset=dataset,changes=dict(sorted(moves.items())),previous_errors=wrong))
    if args.check:
        require(json.loads(args.check.read_text())==out,"transition mismatch")
    print(json.dumps(out,indent=2))

if __name__=='__main__':
    main()

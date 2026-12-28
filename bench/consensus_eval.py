"""Replay a frozen policy with independent predictions. No network, APIs or learning from test."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT),str(HERE)]
import independent
import reference
from run import datasets, require, session
from consensus import Consensus
from intent import normalize


def classify(scope,training,texts):
    binary=ROOT/"cli/blood-route"
    index=Consensus(training)
    keys=session(binary,[dict(op="key",mode="consensus",text=t) for t in texts])
    requests=[]
    ids=[]
    decisions=[("model","empty","")]*len(texts)
    for i,(t,out) in enumerate(zip(texts,keys,strict=True)):
        k=normalize(t,"phrase")
        require(out==({"key":k} if k else {"error":"invalid"}),"key failed")
        if k:
            ids.append(i)
            requests.append(dict(op="route",mode="consensus",text=t,scope=scope,saved_scope=scope,
                                 fresh=True,needs_human=False,stalls=0,missing=False,**index.evidence(k)))
    for i,out in zip(ids,session(binary,requests),strict=True):
        require(out["route"] in ("model","local","human"),"unexpected decision")
        require(bool(out["label"])==(out["route"]=="local"),"label without local match")
        decisions[i]=out["route"],out["reason"],out["label"]
    other=reference.predict(training,texts)
    for i,(row,expected) in enumerate(zip(decisions,other,strict=True)):
        require(row[2]==expected,f"{scope} at {i}: reference mismatch")
    return decisions


def score(queries,decisions):
    tally=Counter(a for a,_,_ in decisions)
    errors=[i for i,((_,actual),(_,_,label)) in enumerate(zip(queries,decisions,strict=True))
            if label and actual!=label]
    return dict(rows=len(queries),local=tally["local"],correct=tally["local"]-len(errors),
                wrong=len(errors),wrong_indices=errors,model=tally["model"],human=tally["human"],
                oos_local=sum(queries[i][1]=="oos" for i in errors),
                coverage_pct=round(100*tally["local"]/len(queries),3))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=HERE/"data")
    p.add_argument("--new-data",type=Path)
    p.add_argument("--validation-only",action="store_true")
    p.add_argument("--check",type=Path)
    args=p.parse_args()
    args.fetch=False
    evidence=set()
    results=[]
    def evaluate(name,split,training,queries,new=False):
        decisions=classify(name,training,[t for t,_ in queries])
        summary=score(queries,decisions)
        row=dict(dataset=name,split=split,**summary,
                 sha256=hashlib.sha256(json.dumps(decisions,separators=(',',':')).encode()).hexdigest())
        if new:
            seen=evidence | {s for s,_ in training}
            keys=[i for i,(s,_) in enumerate(queries) if s not in seen]
            row["without_exact_overlap"]=score([queries[i] for i in keys],[decisions[i] for i in keys])
        results.append(row)
        print(name,split,summary,file=sys.stderr,flush=True)
    for dataset in datasets(args):
        evidence.update(x for split in dataset[2:] for x,_ in split)
        evaluate(*dataset)
    if args.new_data and not args.validation_only:
        for dataset in independent.datasets(args.new_data):
            evaluate(*dataset,new=True)
    if args.check:
        require(json.loads(args.check.read_text())==results,"results mismatch")
    print(json.dumps(results,indent=2))

if __name__=="__main__":
    main()

"""Exhaust every point in a deliberately tiny six-dimensional arithmetic domain."""
from collections import Counter
from itertools import product, islice
import json
from pathlib import Path
import subprocess

def main():
    binary=Path(__file__).resolve().with_name("check-money")
    rows=product(*([range(6)]*6),[False,True],[False,True])
    counts=Counter()
    while batch:=list(islice(rows,4096)):
        request=[]
        for price,n,fee,claim,spent,limit,current,complete in batch:
            request.append(json.dumps(dict(currency="USD",unit_cents=price,quantity=n,
                fee_cents=fee,claimed_cents=claim,spent_cents=spent,cap_cents=limit,
                fresh=current,complete=complete)))
        trial=subprocess.run([binary],input="\n".join(request)+"\n",text=True,check=True,
                             stdout=subprocess.PIPE,timeout=30)
        for values,result in zip(batch,trial.stdout.splitlines(),strict=True):
            price,n,fee,claim,spent,limit,current,complete=values
            # Build receipts by adding each individual unit. Use no multiplication.
            exact = price>0 and n>0 and sum([price]*n+[fee]) == claim
            if exact and (not complete or not current):
                expected="review"
            elif exact and limit >= spent+claim:
                expected="eligible"
            else:
                expected="reject"
            if json.loads(result)["decision"] != expected:
                raise SystemExit(f"Mismatch {values} {result} expected {expected}")
            counts[expected]+=1
    if sum(counts.values()) != 6**6*4:
        raise SystemExit("missing cases")
    print(json.dumps(counts,sort_keys=True))
if __name__=="__main__":
    main()

"""Batch suggestions and reproducible receipts for one private scope. Standard library only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from intent import build_index, lookup, normalize
from consensus import Consensus

def require(ok, message):
    if not ok:
        raise ValueError(message)

def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj

def read(file):
    with file.open("rb") as src:
        raw = src.read(16_777_217)
    require(len(raw) <= 16_777_216, "file exceeds 16 MiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)

def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")

def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()

def check_text(x, limit):
    require(type(x) is str and x.strip() and len(x.encode("utf-8")) <= limit, "bad text or ID")

def validate(bundle):
    require(type(bundle) is dict and bundle.keys() == {"scope","mode","reviewed","queries"},
            "expected scope, mode, reviewed and queries")
    check_text(bundle["scope"], 256)
    require(type(bundle["reviewed"]) is list and len(bundle["reviewed"]) <= 50000, "bad training list")
    require(type(bundle["queries"]) is list and 1 <= len(bundle["queries"]) <= 1000, "expected 1..1000 queries")
    require(bundle["mode"] in ("exact","fold","phrase","consensus"), "bad mode")
    seen = set()
    for row in bundle["reviewed"]:
        require(type(row) is list and len(row) == 2, "bad training pair")
        check_text(row[0], 4096)
        check_text(row[1], 256)
    for q in bundle["queries"]:
        require(type(q) is dict and q.keys() == {"id","text","scope","fresh","needs_human","missing","stalls"},
                "bad query fields")
        check_text(q["id"], 128)
        check_text(q["text"], 4096)
        check_text(q["scope"], 256)
        require(q["scope"] == bundle["scope"], "use a separate evidence file for each scope")
        require(q["id"] not in seen, "duplicate ID")
        seen.add(q["id"])
        require(all(type(q[k]) is bool for k in ("fresh","needs_human","missing")), "expected flags")
        require(type(q["stalls"]) is int and 0 <= q["stalls"] <= 1000000, "bad stall count")

def blood(items):
    proc = subprocess.run([str(ROOT / "cli/blood-route"), "--session"],
                          input=b"".join(encode(x)+b"\n" for x in items),
                          stdout=subprocess.PIPE, timeout=30, check=True)
    rows = [json.loads(r, object_pairs_hook=unique) for r in proc.stdout.splitlines()]
    require(len(rows) == len(items) and all("error" not in row for row in rows), "Blood rejected batch")
    return rows

def reproduce(r, mode):
    """Second policy implementation to detect changes in the Blood output."""
    for condition, dst, why in [
        (r["needs_human"], "human", "required"), (r["stalls"] >= 3, "human", "stalled"),
        (r["missing"], "fetch", "missing"), (r["conflict"], "human", "conflict"),
        (not r["reviewed"], "model", "unreviewed"), (not r["fresh"], "model", "stale"),
        (r["scope"] != r["saved_scope"], "model", "scope")]:
        if condition:
            return dict(route=dst, reason=why, label="")
    if mode=="consensus":
        ok = (r["support"]>=10 and r["least"]>=2 and r["votes"]>=5
              and r["votes"]*5>=4*r["total"] and r["word_gap"]>=100000
              and r["mixed_gap"]>=100000 and r["label"]!="oos")
        if not ok:
            return dict(route="model",reason="weak",label="")
        tokens = set(normalize(r["text"],"phrase").split())
        pair = set(r["example"].split())
        require(len(pair)==2 and pair<=tokens and r["label"], "invalid pair")
        return dict(route="local",reason="match",label=r["label"])
    key, ex = normalize(r["text"], mode), r["example"]
    hit = (len(ex.split()) == 4 and f" {ex} " in f" {key} ") if mode == "phrase" else ex == key
    require(hit and r["label"], "inconsistent candidate")
    return dict(route="local", reason="match", label=r["label"])

def run(bundle):
    validate(bundle)
    mode = bundle["mode"]
    strict = mode=="consensus"
    index = Consensus(bundle["reviewed"]) if strict else build_index(bundle["reviewed"], mode)
    queries = bundle["queries"]
    keys = blood([dict(op="key", mode=mode, text=q["text"]) for q in queries])
    requests = []
    for q, key in zip(queries, keys):
        require(key["key"] == normalize(q["text"], "phrase" if strict else mode), "normalization disagreed")
        fields = {k:v for k,v in q.items() if k != "id"}
        candidate = index.evidence(key["key"]) if strict else lookup(index, key["key"], mode)
        requests.append(dict(op="route", mode=mode, saved_scope=bundle["scope"],
                             **fields, **candidate))
    reports = []
    for q, request, result in zip(queries, requests, blood(requests)):
        require(result == reproduce(request, mode), "reference decision disagreed")
        # Never include raw query text or a candidate from a deferred request.
        support = 0
        if result["route"] == "local":
            support = request["support"] if strict else index[request["example"]][1]
        report = dict(id=q["id"], support=support, **result)
        if strict and result["route"]=="local":
            report["evidence"] = {k:request[k] for k in ("least","votes","total","word_gap","mixed_gap")}
        reports.append(report)
    return {"policy":"blood-route/0.3.0" if strict else "blood-route/0.2.0","mode":mode,"input_sha256":digest(bundle),
            "advisory":True,"decisions":reports}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    p.add_argument("--verify", type=Path, metavar="RECEIPT")
    args = p.parse_args()
    try:
        receipt = run(read(args.evidence))
        if args.verify:
            require(encode(receipt) == encode(read(args.verify)), "receipt mismatch")
            print(f"Verified {len(receipt['decisions'])} decisions against supplied evidence.")
        else:
            print(json.dumps(receipt, indent=2, ensure_ascii=False))
    except (ValueError, RecursionError, OSError, subprocess.SubprocessError) as exc:
        print(f"blood-route: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())

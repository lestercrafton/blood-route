"""Selective routing on frozen public datasets. Python 3 stdlib, no model calls."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import intent

CLINC = "clinc/oos-eval/828f8093932c8fe6ca7936c3d2e52903b1c523de/data/"
BANK = "PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/"
FILES = {
    "clinc-data_full.json": (CLINC + "data_full.json",
                             "36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0"),
    "bank-train.csv": (BANK + "train.csv",
                       "b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b"),
    "bank-test.csv": (BANK + "test.csv",
                      "d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d"),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def load_data(directory, name, fetch):
    path = directory / name
    source, expected = FILES[name]
    if path.is_file():
        raw = path.read_bytes()
    elif fetch:
        url = "https://raw.githubusercontent.com/" + source
        try:
            with urllib.request.urlopen(url, timeout=30) as reply:
                raw = reply.read(4_000_000)
        except urllib.error.URLError:
            # Some macOS Python installs lack local CA roots. curl uses the OS store.
            raw = subprocess.check_output(["curl", "-q", "-fsS", "--proto", "=https",
                                           "--max-time", "30", url])
        require(hashlib.sha256(raw).hexdigest() == expected, f"wrong download hash for {name}")
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(raw)
    else:
        raise SystemExit(f"{path} missing. Supply the data or use --fetch once.")
    require(hashlib.sha256(raw).hexdigest() == expected, f"wrong SHA-256 for {name}")
    return raw.decode("utf-8")


def datasets(args):
    read = lambda name: load_data(args.data, name, args.fetch)
    data = json.loads(read("clinc-data_full.json"))
    training = data["train"] + data["oos_train"]
    require(len(training) == 15100, "unexpected CLINC training set")
    yield "clinc150", "validation", training, data["val"] + data["oos_val"]
    if not args.validation_only:
        yield "clinc150", "test", training, data["test"] + data["oos_test"]
    def bank(name):
        records = csv.DictReader(io.StringIO(read(name), newline=""))
        return [(r["text"], r["category"]) for r in records]
    rows = bank("bank-train.csv")
    require(len(rows) == 10003, "unexpected BANKING77 training set")
    yield "banking77", "validation", [r for i, r in enumerate(rows) if i % 5], rows[::5]
    if not args.validation_only:
        yield "banking77", "test", rows, bank("bank-test.csv")


def reference_features(text, mode):
    """Independent ASCII tokenizer and candidate construction for the recount."""
    if mode == "exact":
        return {text}
    terms = re.findall(r"[A-Za-z0-9]+", text)
    return {" ".join(words).lower() for words in zip(terms, terms[1:], terms[2:], terms[3:])}


def reference_predictions(training, texts, mode):
    votes = defaultdict(Counter)
    for text, label in set(map(tuple, training)):
        for feat in reference_features(text, mode):
            votes[feat][label] += 1
    rules = {}
    for feat, tally in votes.items():
        if "oos" not in tally and len(tally) == 1 and sum(tally.values()) >= (15 if mode == "phrase" else 1):
            rules[feat] = next(iter(tally))
    for text in texts:
        hits = {rules[k] for k in reference_features(text, mode) if k in rules}
        yield hits.pop() if len(hits) == 1 else ""


def session(binary, requests):
    stream = b"".join(json.dumps(r, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
                      for r in requests)
    proc = subprocess.run([str(binary.resolve()), "--session"], input=stream,
                          stdout=subprocess.PIPE, timeout=120, check=True)
    rows = proc.stdout.splitlines()
    require(len(rows) == len(requests), f"{len(requests)} expected responses, got {len(rows)}")
    return [json.loads(row) for row in rows]


def predict(binary, scope, training, texts, mode):
    index = intent.build_index(training, mode)
    keys = session(binary, [dict(op="key", text=t, mode=mode) for t in texts])
    pending = []
    positions = []
    answers = [None] * len(texts)
    for i, (text, result) in enumerate(zip(texts, keys)):
        key = intent.normalize(text, mode)
        if not key:
            require(result == {"error": "invalid"}, f"{i}: empty key must abstain")
            answers[i] = ("invalid", "")
            continue
        require(result == {"key": key}, f"{i}: key mismatch in {mode}")
        hit = intent.lookup(index, key, mode)
        pending.append(dict(op="route", text=text, scope=scope, saved_scope=scope,
                            mode=mode, fresh=True, missing=False, needs_human=False,
                            stalls=0, **hit))
        positions.append(i)
    for i, req, result in zip(positions, pending, session(binary, pending)):
        require("route" in result and "reason" in result and "label" in result,
                f"{i}: missing route verdict {result!r}")
        route, label = result["route"], result["label"]
        if req["conflict"]:
            require(route == "human" and result["reason"] == "conflict", f"{i}: conflict missed")
        elif req["reviewed"]:
            require(route == "local" and label == req["label"], f"{i}: wrong nominated label")
        else:
            require(route == "model", f"{i}: unrecognized fallback {result!r}")
        require((route == "local") == bool(label), f"{i}: invalid label presence")
        answers[i] = (route, label)
    for i, (expected, (_, observed)) in enumerate(zip(reference_predictions(training, texts, mode), answers)):
        require(expected == observed, f"{i}: reference mismatch {expected!r} != {observed!r}")
    return sum(not v[2] for v in index.values()), answers


def evaluate(binary, dataset, split, training, queries, mode):
    texts = [text for text, _ in queries]
    rules, answers = predict(binary, dataset + ":v1", training, texts, mode)
    counts = Counter(route for route, _ in answers)
    local = counts["local"]
    correct = sum(label == truth for (_, label), (_, truth) in zip(answers, queries))
    oos = sum(truth == "oos" for _, truth in queries)
    bad_oos = sum(route == "local" and truth == "oos"
                  for (route, _), (_, truth) in zip(answers, queries))
    digest = hashlib.sha256()
    for answer in answers:
        digest.update((json.dumps(answer, separators=(",", ":")) + "\n").encode())
    return dict(dataset=dataset, split=split, mode=mode, train=len(training),
                rules=rules, queries=len(queries), local=local, correct=correct,
                wrong=local-correct, oos_queries=oos, oos_routed_locally=bad_oos,
                model=counts["model"], human=counts["human"], invalid=counts["invalid"],
                coverage_pct=round(100*local/len(queries), 3),
                local_precision_pct=round(100*correct/local, 3) if local else None,
                predictions_sha256=digest.hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=ROOT / "bench/data")
    p.add_argument("--fetch", action="store_true", help="fetch missing pinned datasets")
    p.add_argument("--mode", choices=("exact", "phrase", "both"), default="both")
    p.add_argument("--validation-only", action="store_true")
    p.add_argument("--binary", type=Path, default=ROOT / "cli/blood-route")
    p.add_argument("--check", type=Path, help="fail on a different reference result")
    args = p.parse_args()
    modes = ["exact", "phrase"] if args.mode == "both" else [args.mode]
    rows = [evaluate(args.binary, *ds, mode) for ds in datasets(args) for mode in modes]
    if args.check:
        require(rows == json.loads(args.check.read_text("utf-8")), "published result mismatch")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()

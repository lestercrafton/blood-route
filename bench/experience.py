"""Repeat the same validation requests with successively larger reviewed histories."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from consensus_eval import HERE, classify, datasets, require, score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=HERE / "data")
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    args.fetch = False
    args.validation_only = True
    results = []
    for name, split, train, queries in datasets(args):
        history = list(train)
        random.Random(42).shuffle(history)
        for pct in (0, 25, 50, 75, 100):
            reviewed = history[:len(history) * pct // 100]
            decisions = classify(name, reviewed, [q for q, _ in queries])
            summary = score(queries, decisions)
            results.append(dict(dataset=name, split=split, percent=pct,
                                reviewed=len(reviewed), **summary))
            print(name, pct, summary, file=sys.stderr, flush=True)
    if args.check:
        require(results == json.loads(args.check.read_text()), "experience curve mismatch")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

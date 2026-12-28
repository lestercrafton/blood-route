"""Explore the frozen policy on CLINC validation as reviewed training data grows."""
import argparse
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import ROOT, evaluate, load_data, require


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=ROOT / "bench/data")
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--binary", type=Path, default=ROOT / "cli/blood-route")
    p.add_argument("--check", type=Path, help="compare with saved curve")
    args = p.parse_args()
    data = json.loads(load_data(args.data, "clinc-data_full.json", args.fetch))
    training = data["train"] + data["oos_train"]
    validation = data["val"] + data["oos_val"]
    random.Random(42).shuffle(training)
    result = []
    for pct in (0, 25, 50, 75, 100):
        reviewed = training[:len(training)*pct//100]
        scores = evaluate(args.binary, "clinc150", "validation", reviewed, validation, "phrase")
        result.append(dict(percent=pct, **scores))
    if args.check:
        require(result == json.loads(args.check.read_text("utf-8")), "curve mismatch")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

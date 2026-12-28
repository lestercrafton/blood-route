"""Synthetic warm host batch. Includes index lookups, two CLI starts and receipt generation."""
from pathlib import Path
from collections import Counter
import json
import platform
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pilot import read, run

data = read(ROOT / "examples/orders.json")
data["queries"] = [dict(data["queries"][i%6], id=f"sample-{i}") for i in range(996)]
warm = run(data)
times = []
for _ in range(15):
    begin = time.perf_counter_ns()
    result = run(data)
    times.append(time.perf_counter_ns() - begin)
    if result != warm:
        raise SystemExit("replications differed")
print(json.dumps(dict(python=platform.python_version(), system=platform.system(),
                      machine=platform.machine(), per_batch=996,
                      routes=Counter(x["route"] for x in result["decisions"]),
                      samples_ns=times, median_ms=round(statistics.median(times)/1e6,3),
                      queries_per_second=round(996e9/statistics.median(times))), indent=2))

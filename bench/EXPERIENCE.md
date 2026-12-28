# Does more reviewed history save work?

On 5,101 validation requests, the consensus rule proposed **44 correct local labels at 25% history and 272 at 100%**. Human referrals grew from 303 to 542. The experiment measures queue assignments, with no model or human resolving the deferred cases.

| Reviewed history | Training rows | Correct local | Wrong local | Model queue | Human queue |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | 0 | 0 | 5,101 | 0 |
| 25% | 5,775 | 44 | 0 | 4,754 | 303 |
| 50% | 11,551 | 139 | 0 | 4,490 | 472 |
| 75% | 17,326 | 206 | 0 | 4,369 | 526 |
| 100% | 23,102 | 272 | 0 | 4,287 | 542 |

We kept the policy and validation requests fixed. The two datasets have separate indexes. For each one, we shuffled its training split once with seed 42 and reused successively larger prefixes. We repeated every decision through the independent scorer. CLINC150 and BANKING77 validation informed the rule design. These are repeated measurements on development data, excluded from the [four test sets](CONSENSUS.md). A single ordering cannot establish that more examples always improve the rule.

### When would the queues cost less?

At full history, the model queue lost 814 requests and the human queue gained 542 compared with empty history. If each queued case is handled once and all costs are in the same units, the condition for lower direct cost is

```text
814 × mean model cost > 542 × mean human cost + added local and evidence costs
```

Even with free local work and evidence, a human review would have to cost less than about **1.50 model calls** on this workload. Errors, repeated attempts, review time and the quality of the final outcome could change the comparison. Measure each before redirecting live work. Keep mandatory review in place.

### Reproduce

After preparing the original data as described in [the benchmark guide](CONSENSUS.md), run from the repository root with the v0.3.0 verification supplement.

```sh
make build
python3 -IB bench/experience.py --check bench/experience.json
```

[Per-dataset counts](experience.json) · [Experiment](experience.py) · [Reference scorer](reference.py)

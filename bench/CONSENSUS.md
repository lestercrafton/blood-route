# Zero observed mistakes on 689 suggestions

A local answer is a proposed intent label. We counted an answer as correct only if it matched the reference label. Deferrals never counted as correct. Every held-out example remains in the denominator. **This experiment made no API calls, measured no cost savings and authorized no operations.**

| Evaluation | Queries | Local | Wrong local | Model queue | Human queue | Local coverage |
|---|---:|---:|---:|---:|---:|---:|
| CLINC150 regression | 5,500 | 288 | 0 | 4,589 | 623 | 5.24% |
| BANKING77 regression | 3,080 | 142 | 0 | 2,668 | 270 | 4.61% |
| MASSIVE en-US new test | 2,974 | 115 | 0 | 2,705 | 154 | 3.87% |
| Snips new test | 700 | 144 | 0 | 438 | 118 | 20.57% |
| **Total** | **12,254** | **689** | **0** | **10,400** | **1,165** | **5.62%** |

[Policy frozen before the two new tests](https://github.com/lestercrafton/blood-route/commit/1ae63b8) · [Nominations and counts by split](consensus-results.json) · [Independent implementation](reference.py) · [Data overlap and attribution](INDEPENDENT.md)

### What happened to the six wrong answers?

On the original 8,580 rows the old phrase rule suggested 427 labels. Of those, 421 were right and six were wrong. The new rule suggested 430 labels, all correct. Only 64 rows received local suggestions from both versions. The new rule deferred 363 former local cases and picked up 366 others. The CLINC150 test was already known during design, so this comparison is a regression check.

| Previous mistake | New recommendation |
|---|---|
| Time zone confused with time | Model |
| Transactions confused with spending history | Human review |
| Reporting a blocked account confused with asking to freeze it | Human review |
| Ingredients confused with a recipe | Model |
| Redeeming rewards confused with international fees | Human review |
| An out-of-scope question labeled as traffic | Model |

[Inspect row numbers and classifications](transitions.json). The six mistakes now abstain. They did not become six correct automated answers.

### What did it cost?

On the same 8,580 requests the original policy sent 8,153 to a model queue. The new policy sent 7,257 to that queue and **893 to a human queue**. A person may cost more than the model call. Before using these queues, count the cost of review, evidence preparation, errors and retries per correctly completed task. No person or model actually handled the deferred rows in this test. The old synthetic timing figure does not measure the new consensus policy.

### What was new?

MASSIVE and Snips were held back from rule selection. Their training data were indexed separately. The new policy proposed 259 of 3,674 labels, all correct. Removing utterances also found verbatim in either prior corpus or the corresponding training split leaves **252 correct suggestions on 3,613 rows**. The new corpora have no explicit out-of-scope subset. Finite benchmarks cannot establish a zero production error rate.

### Repeat the evaluation

With an existing Blood 0.0.25 compiler and Python 3.10+, run these commands from the root. Only the two fetch commands use the network. The reports include validation rows for context. Those rows are excluded from the table above.

```sh
make all
python3 -IB bench/run.py --fetch --check bench/results.json
python3 -IB bench/independent.py --data ../blood-route-data --fetch
make consensus
```

The [policy](LOCK.md) uses reviewed text only. The host counts supporting and contradictory pairs, checks vocabulary, then measures overlap on words and on words with adjacent pairs. Held-out labels never enter the index. The Blood CLI verifies the supplied word pair and thresholds, scope, and review requirements. A separate Python implementation re-derives the nominations from the text. The runner checks every local prediction or abstention before comparing it with the reference label. See [original splits](PROTOCOL.md), [new splits](INDEPENDENT.md) and [scorer](consensus_eval.py).

Use the separate [USD arithmetic example](../money/README.md) to test exact arithmetic. It never consumes a natural language classification.

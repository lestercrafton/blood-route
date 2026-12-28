# Intent routing benchmark · v0.1 and v0.2

[Read the v0.3 comparison](CONSENSUS.md) for the four-corpus results, including the new routes for the six errors below.

A four-word rule suggested a local label for **427 of 8,580** held-out queries. Of those suggestions, **421 were correct and six were wrong**. The remaining 8,153 went to the model queue. No model was called. No money or energy savings were measured. A local label is a suggestion for a queue. It never authorizes an action.

## Official test splits

| Dataset | Mode | Inputs | Local labels | Correct | Wrong | Deferred | Coverage | Local precision |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CLINC150 | v1 exact | 5,500 | 2 | 0 | 2 | 5,498 | 0.04% | 0% |
| CLINC150 | v2 phrase | 5,500 | 313 | 307 | 6 | 5,187 | 5.69% | 98.08% |
| BANKING77 | v1 exact | 3,080 | 0 | 0 | 0 | 3,080 | 0% | Undefined |
| BANKING77 | v2 phrase | 3,080 | 114 | 114 | 0 | 2,966 | 3.70% | 100% |
| Pooled | v1 exact | 8,580 | 2 | 0 | 2 | 8,578 | 0.02% | 0% |
| Pooled | v2 phrase | 8,580 | 427 | 421 | 6 | 8,153 | 4.98% | 98.59% |

V2 produced 421 additional correct suggestions and four more errors in absolute terms. All six v2 errors came from CLINC150, including one of the 1,000 out-of-scope rows. There were no human or invalid routes in these test sets. A test with 114 successes cannot establish perfect reliability on future BANKING77 inputs.

**Development results.** On CLINC150 validation the baseline had one right and two wrong suggestions. On the separate BANKING77 training subset it proposed none. V2 had 207 and 50 correct suggestions respectively, with zero errors across those development rows. Development data informed the choice of phrase length and minimum support. The official test results show why that distinction matters.

## How much reviewed history is needed?

We shuffled the 15,100 CLINC150 training records once using Python's `random.Random(42)` and took nested prefixes. For every prefix we rebuilt the same v2 phrase index and scored the same 3,100 **validation** rows.

| Training share | Reviewed examples | Eligible rules | Local suggestions | Correct | Wrong |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | 0 | 0 | 0 | 0 |
| 25% | 3,775 | 0 | 0 | 0 | 0 |
| 50% | 7,550 | 18 | 67 | 65 | 2 |
| 75% | 11,325 | 40 | 119 | 119 | 0 |
| 100% | 15,100 | 105 | 207 | 207 | 0 |

This [single validation run](curve.json) illustrates a cold start. More evidence can create rules or disqualify existing ones through disagreement. There is no guarantee of monotonic improvement. Validation informed policy selection. Use the separate official test results above to assess errors.

## Inspect the errors

These are zero-based row numbers in the original CLINC150 arrays. No customer data or raw utterances are needed to share an error report.

| Mode | Split | Row | Expected | Suggested |
|---|---|---:|---|---|
| exact | test | 599 | where_are_you_from | how_old_are_you |
| exact | test | 938 | user_name | what_is_your_name |
| phrase | test | 988 | timezone | time |
| phrase | test | 1022 | transactions | spending_history |
| phrase | test | 2922 | account_blocked | freeze_account |
| phrase | test | 3065 | ingredients_list | recipe |
| phrase | test | 3905 | redeem_rewards | international_fees |
| phrase | oos_test | 35 | oos | traffic |

In row 2922, reporting a blocked account and asking to freeze one are materially different. Treat recommendations as advisory, preserve the source and require separate authorization. Even exact training matches had inconsistent labels between splits.

## Reproduce

Use the [project build instructions](../README.md) first. Run from the repository root with Python 3.10+. The first evaluation retrieves three pinned dataset files and checks their SHA-256 digests. Omit `--fetch` for subsequent offline runs. The script uses Python's standard library with an optional fallback to an existing system curl for HTTPS.

```sh
python3 -IB bench/test_index.py
python3 -IB bench/run.py --fetch --check bench/results.json
python3 -IB bench/curve.py --check bench/curve.json
python3 -IB bench/run.py --validation-only --check bench/v2-validation.json
python3 -IB bench/run.py --mode exact --check bench/v1-results.json
python3 -IB bench/run.py --mode exact --validation-only --check bench/v1-validation.json
```

Use `--data DIR` for an existing copy of the data. The expected filenames are `clinc-data_full.json`, `bank-train.csv`, and `bank-test.csv`. To test the original v1 binary separately, add `--binary /path/to/v1` to the exact-mode commands. The v2 executable's exact mode reproduced the original baseline's validation and test prediction digests.

[Protocol and credits](PROTOCOL.md) · [Scorer and independent reference](run.py) · [v1 measurements](v1-results.json) · [Full results](results.json)

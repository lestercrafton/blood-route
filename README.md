# Blood Route

**Which support requests can a local rule classify before an agent calls a model?**

Blood Route suggests a queue, records the evidence used and lets a reviewer replay the decision. It runs offline. A label such as `order_status` describes an intent. It grants no permission to open an order, change an account or move money.

[Run the example](#quickstart) · [Read the benchmark](bench/README.md) · [Inspect the six errors](bench/README.md#inspect-the-errors) · [Check the Blood code](core/src/route.blood) · [Connect an MCP client](#local-mcp)

Experimental v0.2.0 · MIT OR Apache-2.0 · blood_version: 0.0.21

## What changed

The [first version](https://github.com/lestercrafton/blood-route/tree/v0.1.0) reused exact matches. Both matches in the official tests had different labels across splits. V2 adds a rule that requires the same four consecutive words in **15 distinct reviewed examples**, all with one label. Contradictory training evidence disqualifies that rule. Two eligible rules proposing different labels trigger human review.

| Held-out set | Requests | Correct suggestions | Wrong suggestions | Deferred |
| --- | ---: | ---: | ---: | ---: |
| CLINC150 including out-of-scope requests | 5,500 | 307 | 6 | 5,187 |
| BANKING77 | 3,080 | 114 | 0 | 2,966 |
| Total | 8,580 | 421 | 6 | 8,153 |

The phrase rule covered **4.98%** of requests. **98.59%** of its 427 local suggestions matched the reference. One request reporting a blocked account was mistaken for a request to freeze one. Keep all suggestions advisory. The tests made zero model calls and did not measure production savings. Downstream outcomes for deferred cases are unknown.

On one [validation run](bench/README.md#how-much-reviewed-history-is-needed), increasing the reviewed training set from 7,550 to 15,100 raised coverage from 67 to 207 suggestions on 3,100 requests. New evidence can retire rules too. Recheck the policy whenever its inputs change.

## Quickstart

Use an existing Blood 0.0.21 compiler, make and Python 3.10 or newer. The Makefile disables automatic toolchain downloads. No Python packages, API keys or running servers are required.

```sh
make build
python3 -IB pilot.py examples/orders.json
python3 -IB pilot.py examples/orders.json --verify examples/receipt.json
```

The [fictional batch](examples/orders.json) covers a match, an unknown question, missing information, mandatory review, stale evidence and stalled work. The first request should produce `local / match / order_status`. Remove one supporting example and run again. With 14 examples the request falls back to the model queue. The old receipt will fail verification.

### Use your own evidence

Copy the example in private storage. Use an opaque, versioned scope for one tenant, task, access level and policy. Supply independently reviewed text and label pairs. Reserve `oos` for examples outside the supported categories. Keep model predictions out of the reviewed set. The pilot rebuilds the rule index from that file on each run.

Use an opaque ID for each new question. The host supplies evidence freshness, required human review, missing facts and the number of consecutive steps without progress. This program does not discover those facts. Maximum batch size is 1,000 queries and 50,000 reviewed pairs within 16 MiB. All rows must share a scope. A malformed batch stops as a unit.

```sh
python3 -IB pilot.py examples/orders.json > example-result.json
python3 -IB pilot.py examples/orders.json --verify example-result.json
```

Keep the original evidence and [receipt](examples/receipt.json) together under access controls. The receipt includes the policy version, canonical input digest, row IDs, suggestions, reasons and support for the selected rule. Support counts distinct texts for the first matching rule. IDs, labels and digests can be sensitive. Replaying checks consistency against the supplied input. It cannot establish who supplied that input or whether it is true. Someone able to rewrite both files can generate a consistent replacement.

## Decision order

| First applicable condition | Queue | Next step for the host |
| --- | --- | --- |
| Review required or at least three stalled steps | human | Pause for review. |
| Missing evidence | fetch | Request the missing fact through an authorized source. |
| Conflicting candidates | human | Resolve the disagreement. |
| Unreviewed, expired, out of scope or no match | model | Use the existing fallback policy and budget. |
| Reviewed, current, same-scope match | local | Compare the proposed label with an independent answer. |

For a pilot, run alongside the existing process without affecting its decisions. Track total cost per correctly completed request, wrong labels, skipped reviews and missed tasks. A tool call after an agent has started reasoning may already incur inference cost.

## Interfaces

The [host](intent.py) builds a single-scope index and checks support and conflicts. The [Blood core](core/src) computes keys, checks the supplied candidate and applies the decision order above. Its package declares no capabilities. The [CLI](cli/src/main.blood) uses standard I/O and arguments. A raw caller can invent evidence flags. Use a trusted host to obtain those values and keep action permissions separate.

- `exact` requires identical UTF-8 text. `fold` folds ASCII case, collapses space, tab, CR and LF, and removes trailing whitespace and .!? characters. Use only where those differences are immaterial.
- `phrase` extracts runs of ASCII letters and digits, lowercases them and checks a consecutive four-token phrase. Other characters are separators. A nonempty text with an empty normalized key is invalid. The raw CLI checks one candidate. Use the pilot for the full support and conflict checks.
- The CLI accepts one JSON object on stdin up to 65,536 bytes, or one per line with `--session`. Invalid input returns `{"error":"invalid"}` and exit code 2 in one-shot mode. In a session the next line can proceed. Any failure requires a fallback. Do not use malformed results.
- All fields shown below are required. Text and example are limited to 4,096 UTF-8 bytes each, scope and label fields to 256 bytes, stalls to 0–1,000,000. The current scope and input text must be nonempty.

```sh
echo '{"op":"key","mode":"fold","text":"Order Status?"}' | cli/blood-route
echo '{"op":"route","mode":"exact","text":"hello","example":"hello","label":"greeting","scope":"support:v1","saved_scope":"support:v1","reviewed":true,"conflict":false,"fresh":true,"needs_human":false,"missing":false,"stalls":0}' | cli/blood-route
```

### Local MCP

From the built checkout run `python3 -I mcp_stdio.py` over stdio. [Example client configuration](antigravity/blood-route/mcp_config.json). Replace the relative path with the full path if running elsewhere. The two read-only tools are `route_key` and `route_decide`. They take the corresponding objects above without `op`. They support exact and fold only. The server performs no retrieval or dispatch. Keys can contain the full input. Use only redacted examples.

The [standalone skill](agensi/blood-route-check/SKILL.md) provides independent Python checks for these two modes. Run `python3 -I agensi/blood-route-check/scripts/route_verify.py demo` without a compiler.

## Verification

```sh
make all
python3 -IB bench/run.py --fetch --check bench/results.json
make recount
python3 -IB bench/timing.py
```

Only the optional `--fetch` step retrieves public evaluation data. See [dataset licenses and frozen protocol](bench/PROTOCOL.md). The scorer reconstructs every prediction with a second implementation and compares it to the expected label. The batch pilot uses a separate policy check but shares the host index. Compiler checks include two negative capability probes. Other tests cover 1,536 policy combinations, malformed input, altered receipts and MCP behavior.

[One timing run](bench/timing.json) on an Apple M3 Max took a median 30.594 ms per 996 requests over 15 batches. This repeats six synthetic requests against 15 examples in a warm Python process. It includes two Blood CLI starts, indexing and in-memory receipt generation. Actual throughput depends on the input distribution, index size, runtime and hardware.

Blood is pre-alpha. This project is for evaluation and read-only integration. It does not sign evidence, authenticate users, send requests, or certify settlement, insurance or financial decisions.

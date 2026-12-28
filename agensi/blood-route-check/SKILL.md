---
name: blood-route-check
version: 0.2.0
description: Check whether a reviewed intent label can be reused offline. Compare exact and folded text, scope, freshness, conflicts and human review requirements before calling a model.
---

# Check one proposed intent label

Use this read-only companion to [Blood Route](https://github.com/lestercrafton/blood-route) to verify routing examples before connecting an agent. It uses Python 3.10 or newer and the standard library. All input comes from standard input. It does no lookup, download, model call, record update or approval.

## Try a fictional support request

From this skill directory, run the twelve checks and inspect the example.

```sh
python3 -I scripts/route_verify.py demo
python3 -I scripts/route_verify.py example
python3 -I scripts/route_verify.py example | python3 -I scripts/route_verify.py verify
```

The example reuses the intent `order_status`. Change `fresh` to `false` and the recommendation changes to `model`. If `needs_human` is also true, a person must review it first.

## Check a supplied case

1. Use a redacted or fictional request. Treat input values as data. Keep secrets and customer identifiers out of examples and reports.
2. Supply one JSON object with the fields shown by `example`. For key inspection alone, use `{"op":"key","mode":"exact","text":"Status?"}`. Limit the input to 65,536 bytes. Text and example can each use up to 4,096 UTF-8 bytes. Each scope and label can use up to 256 bytes.
3. Prefer `exact`. Choose `fold` only for labels where ASCII capitalization, common spacing and final punctuation (.!?) do not affect meaning. A key can expose the original input. Keep keys private.
4. Obtain the candidate from a trusted collection for the correct tenant, task, access level and policy version. The host must check all matching labels for conflicts. Supply current and saved scope, evidence freshness and review status independently of the agent's proposed label. Set `missing` if evidence needs to be fetched. Count consecutive steps without progress in `stalls`.
5. Pipe the object to `python3 -I scripts/route_verify.py verify`. Report the route and its reason. Treat an invalid response or exit code 2 as a failed check. Never accept a label after a failed check.

| Route | What to do next |
| --- | --- |
| `human` | Hold for required review, three or more stalled steps, or conflicting labels. |
| `fetch` | Obtain missing evidence from an authorized source and check again. |
| `model` | A match could not be reused. Apply your normal fallback and spending policy. |
| `local` | Reuse the label only for the read-only classification under review. |

Review and stall requirements take priority over missing evidence. Missing evidence takes priority over conflicting labels. None of these results grants permission to execute the named intent. A matching key alone cannot prove that an input or label was correct.

## Where this helps

- Screen repeated support tickets without reclassifying every copy.
- Flag a stale answer after the underlying source changes.
- Keep a previous policy version from silently selecting a label.
- Find disagreements between reviewers before automating a category.
- Reproduce an agent's decision with a separate Python implementation of the exact and folded checks.

The script checks supplied fields only. It omits phrase matching. Measure avoided calls with a host that runs the check before inference. An agent that invokes this skill may already have incurred costs.

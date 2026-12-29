# Check one proposed USD amount

This offline experiment asks whether the arithmetic on a **single positive USD line item** fits a supplied spending cap. It returns a reason for every decision. It cannot authorize a charge, reserve a budget, read an account or initiate a transfer. There is no model call, dispatch function or connection to another system. The checker has its own pinned Blood workspace and runs separately from the intent router.

## Try it

With Blood 0.0.25 and Python 3.10+ already available, run these commands from this directory.

```sh
make build
printf '%s\n' '{"currency":"USD","unit_cents":99,"quantity":2,"fee_cents":1,"claimed_cents":199,"spent_cents":301,"cap_cents":500,"fresh":true,"complete":true}' | ./check-money
```

Two items at 99 cents plus a 1-cent fee total 199 cents. With 301 cents already spent, the new total lands exactly on the 500-cent cap. The checker returns `{"decision":"eligible","reason":"exact"}`. Increase prior spending by one cent and it returns `{"decision":"reject","reason":"cap"}`. Mark the original evidence stale and it returns `{"decision":"review","reason":"stale"}`.

## Input and decision order

Send one flat JSON object per line with exactly the nine fields shown above. Use unescaped printable ASCII plus JSON whitespace. Each line may contain at most 4,096 bytes excluding the newline. The scanner rejects array brackets and additional opening braces anywhere. Currency is a string. The six numeric fields must be unsigned base-10 integer tokens in 0 through 18,446,744,073,709,551,615. Use integer cents and a whole quantity. Fractions, exponents, signs and quoted numbers are invalid. The two flags are JSON booleans.

The first applicable row decides the result.

| Decision | Reason | Condition |
| --- | --- | --- |
| reject | invalid | Missing, unknown, duplicate, mistyped or out-of-range field, invalid format or oversized line |
| reject | currency | Currency differs from `USD` |
| reject | zero | Unit price or quantity is zero |
| reject | overflow | The product or the product plus the fee exceeds the unsigned 64-bit range |
| reject | mismatch | The invoice total differs from the claimed amount by even one cent |
| review | incomplete | The host reports incomplete evidence |
| review | stale | The host reports stale evidence |
| reject | cap | The supplied prior spending plus the claim would exceed the cap |
| eligible | exact | All checks above pass |

The [rule](rule/src/check.blood) has an empty capability list. Blood checks multiplication and addition for overflow. It compares the total with the remaining allowance after verifying that prior spending is within the cap. The [CLI](cli/src/main.blood) has standard I/O access only. A successful stream exit can include rejected rows. A consumer must validate one response per input, in order, and stop on any missing, malformed or unexpected result.

## Reproduce the result

```sh
make check
make build
python3 -IB benchmark.py
```

Compare the printed JSON with [results.json](results.json). `make` runs all three steps. The recorded run used Blood 0.0.21 and Python 3.13 on Apple silicon. Five tests passed in the VM and in release mode. Each also ran the one-cent boundary property with 256 explicit seeds.

[The benchmark](benchmark.py) compares every decision **and** reason with a separate Python implementation using unbounded integers. The oracle forms the full invoice and spending sum directly. A mismatch, missing row, crash or timeout fails the run. A fixed seed generates 20 groups of 50,000 distinct synthetic rows. The fee cycles through a permutation of one million values. Cases include exact caps, prices above 2⁵³, wrong currencies, one-cent discrepancies, missing evidence flags, and sums or products that would wrap in unchecked arithmetic.

| Expected result | Cases | Disagreements |
| --- | ---: | ---: |
| Eligible on supplied arithmetic | 250,000 | 0 |
| Reject | 600,000 | 0 |
| Human review | 150,000 | 0 |
| **Total arithmetic cases** | **1,000,000** | **0** |

A separate framing and parsing suite matched all 149 cases, including 144 invalid inputs. It checks duplicate and missing fields, out-of-range amounts, floats, malformed lines, recovery after a long line and a final record without a trailing newline.

## Limits

These synthetic cases test a deliberately small arithmetic contract. They do not establish a production error rate or universal correctness. The generator and reference share a specification and were developed for this project. They cannot reveal an incorrect business rule that both implementations share.

The caller supplies every value, including prior spending, evidence status and the cap. A fabricated snapshot can pass. This test cannot check source authenticity, concurrent reservations, duplicate claims, vendor identity, permission to spend, tax, discounts, foreign exchange or settlement. It keeps no state across lines. Two identical input lines produce two identical verdicts. Any use with real funds requires separate evidence, accounting controls and authorization.

## Exhaustive small-domain cross-check

Run `python3 -IB exhaustive.py` after building. This second checker adds each unit separately. It visits every combination of the six numeric inputs from 0 through 5 inclusive and both values of both flags for USD. All **186,624** decisions agreed, including 109 eligible, 2,916 for review and 183,599 rejected. See [counts](exhaustive.json). The exhaustive claim applies only to that small domain. The million-row run separately probes larger values and overflow.

## What is proved?

The [Lean 4 proof](CheckBill.lean) shows that **for every parsed record**, a model of the checked 64-bit operations in [check_bill](rule/src/check.blood) gives exactly the same verdict and reason as an unbounded integer specification. It covers every combination of the six unsigned 64-bit numbers, USD versus other currency, and the two evidence flags. It includes overflow, one-cent differences, prior spending above the cap and equality at the cap.

The model checks the product and sum for overflow before using fixed-width results. The specification calculates the total directly with natural numbers. The cap lemma proves that the guarded subtraction agrees with an unbounded spending sum. Changing the modeled rejection condition from strictly above the remaining cap to at or above it breaks the proof.

This is a manual translation of the arithmetic and decision order. A reviewer still has to check the translation and the intended policy. The proof assumes the specified behavior of the Blood checked operations. It does not verify the Blood compiler, machine code, wire format, evidence source or concurrent spending. The executable tests above are separate evidence.

With an existing Lean 4.19.0 binary, from the repository root run

```sh
python3 -IB money/verify_proof.py --lean /path/to/lean
```

The wrapper checks the v0.3.0 Blood source fingerprint to flag edits, runs the theorem checker, and verifies the reported dependencies of `CheckBill.equivalent` against the three standard axioms used here. A matching fingerprint detects source drift only. The theorem can also be checked directly with `lean money/CheckBill.lean` using the same compiler and its standard library.

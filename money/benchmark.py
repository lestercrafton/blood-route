#!/usr/bin/env python3
"""Reproduce a synthetic USD arithmetic check. No network, model or external data."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from subprocess import check_output

BINARY = Path(__file__).resolve().with_name("check-money")
MAX = 2**64 - 1
FIELDS = ("currency", "unit_cents", "quantity", "fee_cents", "claimed_cents",
          "spent_cents", "cap_cents", "fresh", "complete")
SEED = 20261228
TOTAL = 1_000_000
BATCH = 5000
INVALID = ("reject", "invalid")
OK = ("eligible", "exact")


def reference(row):
    """Unbounded integers. No u64 arithmetic, wrapping or guarded cap subtraction."""
    currency, unit, n, fee, claim, spent, cap, fresh, complete = row
    if currency != "USD":
        return "reject", "currency"
    if min(unit, n) == 0:
        return "reject", "zero"
    invoice = sum((unit * n, fee))
    if invoice.bit_length() > 64:
        return "reject", "overflow"
    if claim != invoice:
        return "reject", "mismatch"
    if not complete:
        return "review", "incomplete"
    if not fresh:
        return "review", "stale"
    if sum((spent, invoice)) > cap:
        return "reject", "cap"
    return OK


def generate(rng, i):
    # Multiplication by a coprime constant permutes 0..999999. The fee therefore
    # uniquely identifies a row, even when all other values happen to coincide.
    fee = (i * 719_357 + 509) % TOTAL
    unit = rng.randrange(1, 1_000_001)
    n = rng.randrange(1, 50_001)
    spent = rng.randrange(1, 1_000_000_001)
    claim = unit * n + fee
    cap = spent + claim
    currency, fresh, complete = "USD", True, True
    group = i % 20
    if group == 0:  # exact fit
        pass
    elif group == 1:
        cap += rng.randrange(1, 1_000_001)
    elif group == 2:
        cap -= 1
    elif group == 3:
        cap = spent - 1
    elif group == 4:
        claim += 1
    elif group == 5:
        claim -= 1
    elif group == 6:
        currency = rng.choice(("EUR", "CAD", "JPY", "usd", "USD "))
    elif group == 7:
        fresh = False
    elif group == 8:
        complete = False
    elif group == 9:
        spent, cap = MAX - claim, MAX
    elif group == 10:
        spent, cap = MAX - claim + 1, MAX
    elif group == 11:
        unit, n = 2**63 + rng.randrange(2**62), 2
        claim, cap = (unit * n + fee) & MAX, MAX
    elif group == 12:
        # The fee here is nonzero, as (i * 719357 + 509) mod 20 == 13.
        unit, n, claim, cap = MAX - fee + 1, 1, 0, MAX
    elif group == 13:
        n, claim = 0, fee
    elif group == 14:
        unit, claim = 0, fee
    elif group == 15:
        unit, n = 2**53 + rng.randrange(2**40), 1
        claim, cap = unit + fee + 1, MAX
    elif group == 16:
        unit, n = 2**53 + rng.randrange(2**40), 1
        claim, cap = unit + fee, MAX
    elif group == 17:
        # Independent, broad-range random values with a deliberately loose claim.
        unit, n, claim, spent, cap = (rng.getrandbits(64) for _ in range(5))
    elif group == 18:
        fresh, complete, cap = False, False, 0
    elif group == 19:
        n = rng.randrange(1, 2**32)
        unit = rng.randrange(1, (MAX - fee - spent) // n + 1)
        claim = unit * n + fee
        cap = rng.randrange(spent + claim, MAX + 1)
    return currency, unit, n, fee, claim, spent, cap, fresh, complete


def encode(row):
    return json.dumps(dict(zip(FIELDS, row)), separators=(",", ":")).encode("ascii")


def parser_cases():
    base = encode(("USD", 99, 2, 1, 199, 301, 500, True, True))
    fields = json.loads(base)
    yield base, OK
    yield base.ljust(4096), OK
    yield base.ljust(4097), INVALID
    yield base.ljust(65537), INVALID
    yield base + b"\r", OK
    yield json.dumps(dict(reversed(list(fields.items())))).encode(), OK
    for name in fields:
        fewer = fields.copy()
        del fewer[name]
        yield json.dumps(fewer).encode(), INVALID
        repeated = json.dumps({name: fields[name]}).encode()
        yield repeated[:-1] + b"," + base[1:], INVALID
        yield json.dumps(fields | {name: None}).encode(), INVALID
    for name in FIELDS[1:7]:
        number = ('"' + name + '":' + str(fields[name])).encode()
        for value in (b"00", b"+1", b"-0", b"-1", b"1.0", b"1e0", b"true",
                      b"false", b'"1"', b"18446744073709551616", b"[]",
                      b"{}", b"NaN", b"Infinity", b"9" * 1000):
            yield base.replace(number, b'"' + name.encode() + b'":' + value), INVALID
    for name in ("fresh", "complete"):
        for value in (1, 0, "yes", "true", [], {}):
            yield json.dumps(fields | {name: value}).encode(), INVALID
    for bad in (b"", b" ", b"{}", b"[]", base + b"{}", base + b"junk", base[:-1],
                base[:-1] + b",}", base[:-1] + b',"extra":1}',
                base.replace(b"USD", b"U\\u0053D"), base.replace(b"USD", b"U\xffD"),
                base.replace(b'"spent_cents"', b'"spent_\\u0063ents"'), base + b"\x00"):
        yield bad, INVALID
    yield base, OK


def run_batch(cases, report, start, final_newline=True):
    lines = b"\n".join(line for line, _ in cases) + (b"\n" if final_newline else b"")
    answers = check_output([BINARY], input=lines, timeout=60).splitlines()
    if len(answers) != len(cases):
        raise RuntimeError(f"Expected {len(cases)} outputs, received {len(answers)}")
    for offset, (result, (line, want)) in enumerate(zip(answers, cases)):
        actual = json.loads(result)
        if actual != dict(zip(("decision", "reason"), want)):
            raise RuntimeError(f"Case {start + offset}: {line[:300]!r} {want=} {actual=}")
        report["/".join(want)] += 1
    return lines


def main():
    rng = Random(SEED)
    parser, arithmetic = Counter(), Counter()
    run_batch(list(parser_cases()), parser, 0, final_newline=False)
    checksum = sha256()
    for start in range(0, TOTAL, BATCH):
        rows = (generate(rng, i) for i in range(start, min(TOTAL, start + BATCH)))
        cases = [(encode(r), reference(r)) for r in rows]
        checksum.update(run_batch(cases, arithmetic, start))
    result = {"seed": SEED, "arithmetic_rows": arithmetic.total(), "parser_rows": parser.total(),
              "arithmetic_input_sha256": checksum.hexdigest(), "arithmetic_matches": arithmetic,
              "parser_matches": parser, "disagreements": 0}
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

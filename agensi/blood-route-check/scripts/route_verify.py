#!/usr/bin/env python3
"""Independent read-only check of Blood Route's exact and fold decisions."""

import json
import re
import sys

EXAMPLE = {
    "op": "route", "mode": "fold", "text": "Where is my order?",
    "example": "where is my order", "label": "order_status",
    "scope": "demo:support:v1", "saved_scope": "demo:support:v1",
    "reviewed": True, "fresh": True, "conflict": False, "missing": False,
    "needs_human": False, "stalls": 0,
}
LIMITS = {"text": 4096, "example": 4096, "label": 256, "scope": 256, "saved_scope": 256}
LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def normalize(text, mode):
    if mode == "fold":
        text = re.sub(r"[ \t\r\n]+", " ", text.translate(LOWER))
        text = text.lstrip(" ").rstrip(" .!?")
    if not text:
        raise ValueError
    return text


def check(row):
    if type(row) is not dict or row.get("mode") not in ("exact", "fold"):
        raise ValueError
    if row.get("op") not in ("key", "route"):
        raise ValueError
    expected = {"op", "text", "mode"} if row["op"] == "key" else set(EXAMPLE)
    if row.keys() != expected:
        raise ValueError
    for name, value in row.items():
        if type(value) is not type(EXAMPLE[name]):
            raise ValueError
        if name in LIMITS and len(value.encode("utf-8")) > LIMITS[name]:
            raise ValueError
    key = normalize(row["text"], row["mode"])
    if row["op"] == "key":
        return {"key": key}
    if not row["scope"] or not 0 <= row["stalls"] <= 1_000_000:
        raise ValueError
    example = row["example"] and normalize(row["example"], row["mode"])
    rules = (
        (row["needs_human"], "human", "required"),
        (row["stalls"] >= 3, "human", "stalled"),
        (row["missing"], "fetch", "missing"),
        (row["conflict"], "human", "conflict"),
        (not row["reviewed"], "model", "unreviewed"),
        (not row["fresh"], "model", "stale"),
        (row["scope"] != row["saved_scope"], "model", "scope"),
        (not row["label"] or example != key, "model", "miss"),
        (True, "local", "match"),
    )
    for applies, route, reason in rules:
        if applies:
            return {"route": route, "reason": reason,
                    "label": row["label"] if route == "local" else ""}


def demo():
    cases = [
        ({}, "local", "match"),
        ({"mode": "exact"}, "model", "miss"),
        ({"needs_human": True, "stalls": 4}, "human", "required"),
        ({"stalls": 3, "missing": True}, "human", "stalled"),
        ({"missing": True, "conflict": True}, "fetch", "missing"),
        ({"conflict": True, "reviewed": False}, "human", "conflict"),
        ({"reviewed": False, "fresh": False}, "model", "unreviewed"),
        ({"fresh": False, "scope": "new"}, "model", "stale"),
        ({"saved_scope": "old"}, "model", "scope"),
        ({"example": ""}, "model", "miss"),
        ({"text": "WHERE\tIS  MY ORDER.!! "}, "local", "match"),
        ({"label": ""}, "model", "miss"),
    ]
    for changes, route, reason in cases:
        expected = {"route": route, "reason": reason,
                    "label": EXAMPLE["label"] if route == "local" else ""}
        if check(EXAMPLE | changes) != expected:
            raise RuntimeError("Routing check failed")
    return {"passed": len(cases), "version": "0.2.0"}


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


def main():
    if sys.argv[1:] == ["demo"]:
        return demo()
    if sys.argv[1:] == ["example"]:
        return EXAMPLE
    if sys.argv[1:] != ["verify"]:
        raise SystemExit("Usage: route_verify.py demo | example | verify")
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    return check(data)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), separators=(",", ":")))
    except (ValueError, RecursionError):
        print('{"error":"invalid"}')
        sys.exit(2)

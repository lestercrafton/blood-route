#!/usr/bin/env python3
"""Read-only MCP tools for one local Blood Route binary. Run with python3 -I."""

import json
import math
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# In isolated mode the script directory is omitted. Import only from this
# installation and Python's isolated search path, never a caller-supplied path.
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import pilot

CLI = ROOT / "cli" / "blood-route"
LIMIT = 65_536
INFO = {"name": "blood-route", "version": "0.3.0"}
CAPABILITIES = {"tools": {"listChanged": False}}
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26")
MODERN = "2026-07-28"
PREFIX = "io.modelcontextprotocol/"
ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False,
               "idempotentHint": True, "openWorldHint": False}


def string(limit, description, required=False):
    return {"type": "string", "maxLength": limit, "minLength": int(required),
            "description": f"{description} Maximum {limit} UTF-8 bytes."}


KEY = {
    "mode": {"type": "string", "enum": ["exact", "fold"],
             "description": "Use exact unless case, spacing and final .!? are immaterial."},
    "text": string(4096, "Redacted intent text.", True),
}
DECIDE = {
    **KEY,
    "example": string(4096, "Previously classified text, or empty when unavailable."),
    "label": string(256, "Candidate intent label, or empty for no label."),
    "scope": string(256, "Active access scope, task and policy version combined.", True),
    "saved_scope": string(256, "Scope stored with the example."),
    "reviewed": {"type": "boolean", "description": "Has the candidate been reviewed?"},
    "fresh": {"type": "boolean", "description": "Is the evidence still current?"},
    "conflict": {"type": "boolean", "description": "Are there conflicting candidate labels?"},
    "missing": {"type": "boolean", "description": "Does the task require more evidence?"},
    "needs_human": {"type": "boolean", "description": "Does policy require human review?"},
    "stalls": {"type": "integer", "minimum": 0, "maximum": 1_000_000,
               "description": "Consecutive steps without progress."},
}
QUERY = {
    "id": string(128, "Unique opaque query ID.", True),
    "text": string(256, "Redacted text to classify.", True),
    **{key: DECIDE[key] for key in ("scope", "fresh", "needs_human", "missing", "stalls")},
}
CONSENSUS = {
    "scope": DECIDE["scope"],
    "mode": {"type": "string", "enum": ["consensus"]},
    "reviewed": {
        "type": "array", "maxItems": 128,
        "description": "Independently reviewed [text, label] pairs for one scope.",
        "items": {"type": "array", "minItems": 2, "maxItems": 2,
                  "items": string(256, "Reviewed text or intent label.", True)},
    },
    "queries": {
        "type": "array", "minItems": 1, "maxItems": 8,
        "items": {"type": "object", "properties": QUERY, "required": list(QUERY),
                  "additionalProperties": False},
    },
}
SPECS = {
    "route_key": ("key", KEY, "Compute an exact or folded lookup key. The key may contain the original text."),
    "route_decide": ("route", DECIDE, "Check one candidate for read-only intent reuse. Returns a suggestion only. No lookup, model call or approval occurs."),
    "route_consensus": ("consensus", CONSENSUS, "Compare up to eight redacted queries with up to 128 reviewed pairs in one scope. Returns advisory decisions. No external lookup, model call or approval occurs."),
}
TOOLS = [
    {"name": name, "description": description, "annotations": ANNOTATIONS,
     "inputSchema": {"type": "object", "properties": props,
                     "required": list(props), "additionalProperties": False}}
    for name, (_, props, description) in SPECS.items()
]


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def finite(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError
    return number


def parse(raw):
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                     parse_constant=finite, parse_float=finite)
    # Reject isolated surrogate escapes in keys and values, including metadata.
    encode(obj)
    return obj


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def valid_value(value, spec):
    if "enum" in spec:
        return value in spec["enum"]
    kind = spec["type"]
    if kind == "string":
        return type(value) is str and spec["minLength"] <= len(value.encode()) <= spec["maxLength"]
    if kind == "boolean":
        return type(value) is bool
    if kind == "integer":
        return type(value) is int and spec["minimum"] <= value <= spec["maximum"]
    if kind == "array":
        return (type(value) is list and spec.get("minItems", 0) <= len(value) <= spec["maxItems"]
                and all(valid_value(item, spec["items"]) for item in value))
    return kind == "object" and valid(value, spec["properties"])


def valid(args, schema):
    return (type(args) is dict and args.keys() == schema.keys()
            and all(valid_value(args[key], spec) for key, spec in schema.items()))


def failure(message):
    return {"content": [{"type": "text", "text": message}], "isError": True}


def success(result):
    return {"content": [{"type": "text", "text": encode(result).decode()}],
            "structuredContent": result, "isError": False}


def invoke(name, args):
    op, schema, _ = SPECS[name]
    if not valid(args, schema):
        return failure("Invalid arguments. Check required fields, types and UTF-8 byte limits.")
    if op == "consensus":
        try:
            return success(pilot.run(args))
        except (ValueError, RecursionError, OSError, subprocess.SubprocessError):
            return failure("Could not verify the batch. Check IDs, scope, inputs and the local build.")
    try:
        proc = subprocess.run(
            [str(CLI)], input=encode({"op": op, **args}) + b"\n",
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={}, timeout=5,
        )
        if proc.returncode == 2:
            return failure("Invalid input. Check for an empty key after folding.")
        if proc.returncode or len(proc.stdout) > LIMIT:
            return failure("The local router failed.")
        result = parse(proc.stdout)
        fields = {"key"} if op == "key" else {"route", "reason", "label"}
        if type(result) is not dict or result.keys() != fields or not all(
                isinstance(value, str) for value in result.values()):
            return failure("Unexpected router output.")
    except (OSError, ValueError, RecursionError, subprocess.TimeoutExpired):
        return failure("Could not run the local router. Check the local build.")
    return success(result)


def error(req_id, code, message, **data):
    detail = {"code": code, "message": message}
    if data:
        detail["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": detail}


class Server:
    def __init__(self):
        self.initializing = self.ready = False
        self.calls = deque()

    def handle(self, req):
        if (type(req) is not dict or req.get("jsonrpc") != "2.0" or
                type(req.get("method")) is not str):
            return error(None, -32600, "Invalid request")
        method, params = req["method"], req.get("params", {})
        if "id" not in req:
            if method == "notifications/initialized" and self.initializing:
                self.ready = True
            return None
        req_id = req["id"]
        if type(req_id) not in (int, str):
            return error(None, -32600, "Invalid id")
        if type(params) is not dict or type(params.get("_meta", {})) is not dict:
            return error(req_id, -32602, "Invalid parameters")
        meta = params.get("_meta", {})
        modern = method == "server/discover" or PREFIX + "protocolVersion" in meta
        if modern:
            version = meta.get(PREFIX + "protocolVersion")
            if type(version) is not str or type(meta.get(PREFIX + "clientCapabilities")) is not dict:
                return error(req_id, -32602, "Missing or invalid request metadata")
            if version != MODERN:
                return error(req_id, -32022, "Unsupported protocol version",
                             supported=[MODERN], requested=version)

        if method == "initialize" and not modern:
            version = params.get("protocolVersion")
            if self.initializing or type(version) is not str:
                return error(req_id, -32602, "Invalid initialization")
            self.initializing = True
            result = {"serverInfo": INFO, "capabilities": CAPABILITIES,
                      "protocolVersion": version if version in LEGACY else LEGACY[0]}
        elif method == "ping":
            result = {}
        elif method == "server/discover":
            result = {"supportedVersions": [MODERN], "capabilities": CAPABILITIES,
                      "ttlMs": 0, "cacheScope": "private"}
        elif not modern and not self.ready:
            return error(req_id, -32602, "Initialize first or provide request metadata")
        elif method == "tools/list":
            if "cursor" in params:
                return error(req_id, -32602, "Invalid cursor")
            result = {"tools": TOOLS}
            if modern:
                result.update(ttlMs=0, cacheScope="private")
        elif method == "tools/call":
            name = params.get("name")
            if type(name) is not str or name not in SPECS:
                return error(req_id, -32602, "Unknown tool")
            now = time.monotonic()
            while self.calls and now - self.calls[0] >= 10:
                self.calls.popleft()
            if len(self.calls) >= 60:
                result = failure("Too many requests. Limit is 60 tool calls per 10 seconds.")
            else:
                self.calls.append(now)
                result = invoke(name, params.get("arguments"))
        else:
            return error(req_id, -32601, "Method not found")
        if modern:
            result.update(resultType="complete", _meta={PREFIX + "serverInfo": INFO})
        return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main():
    server = Server()
    stream = sys.stdin.buffer
    while line := stream.readline(LIMIT + 1):
        if len(line) > LIMIT:
            while line and not line.endswith(b"\n"):
                line = stream.readline(LIMIT + 1)
            reply = error(None, -32600, "Line exceeds 65536 bytes")
        else:
            try:
                reply = server.handle(parse(line))
            except (ValueError, RecursionError):
                reply = error(None, -32700, "Invalid JSON")
        if reply is not None:
            sys.stdout.buffer.write(encode(reply) + b"\n")
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()

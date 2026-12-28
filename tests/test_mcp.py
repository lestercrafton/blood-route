"""Black-box MCP bridge tests and independent skill checks. Run after make build."""

from itertools import product
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "agensi" / "blood-route-check" / "scripts" / "route_verify.py"
EXAMPLE = ROOT / "examples" / "consensus.json"
PYTHON = [sys.executable, "-B", "-I"]
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientCapabilities": {}}
BASE = {"mode": "fold", "text": "Status?", "example": "status", "label": "status",
        "scope": "demo:v1", "saved_scope": "demo:v1", "reviewed": True,
        "fresh": True, "conflict": False, "needs_human": False, "missing": False,
        "stalls": 0}


def request(number, method, **params):
    return {"id": number, "jsonrpc": "2.0", "method": method, "params": params}


def call(number, args, name="route_decide"):
    return request(number, "tools/call", name=name, arguments=args)


INIT = [
    request(0, "initialize", protocolVersion="2025-11-25", capabilities={},
            clientInfo={"name": "tests", "version": "1"}),
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
]


def run(*messages):
    raw = b"".join((msg if type(msg) is bytes else json.dumps(msg).encode()) + b"\n"
                   for msg in messages)
    child = subprocess.run([*PYTHON, ROOT / "mcp_stdio.py"], input=raw,
                           capture_output=True, timeout=20, check=True)
    if child.stderr:
        raise AssertionError(child.stderr)
    return [json.loads(line) for line in child.stdout.splitlines()]


class Bridge(unittest.TestCase):
    def test_lifecycle(self):
        init, listing, ping = run(*INIT, request(1, "tools/list"), request(2, "ping"))
        self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(init["result"]["serverInfo"]["version"], "0.3.0")
        tools = listing["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["route_key", "route_decide", "route_consensus"])
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["openWorldHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        self.assertEqual(ping["result"], {})

    def test_consensus_example(self):
        sample = json.loads(EXAMPLE.read_bytes())
        expected = json.loads(subprocess.check_output([*PYTHON, ROOT / "pilot.py", EXAMPLE], timeout=10))
        _, legacy, modern = run(*INIT, call(1, sample, "route_consensus"),
                                request(2, "tools/call", name="route_consensus",
                                        arguments=sample, _meta=META))
        for response in [legacy, modern]:
            result = response["result"]
            self.assertFalse(result["isError"])
            self.assertEqual(result["structuredContent"], expected)
            self.assertEqual(json.loads(result["content"][0]["text"]), expected)
        self.assertTrue(expected["advisory"])
        self.assertEqual(expected["policy"], "blood-route/0.3.0")
        rows = expected["decisions"]
        self.assertEqual([r["route"] for r in rows],
                         ["local", "model", "fetch", "human", "model", "human"])
        self.assertEqual(rows[0]["label"], "order_status")
        self.assertTrue(all(r["label"] == "" and "evidence" not in r for r in rows[1:]))

    def test_consensus_limits_and_recovery(self):
        sample = json.loads(EXAMPLE.read_bytes())
        query = sample["queries"][0]
        eight = [query | {"id": str(i)} for i in range(8)]
        reviewed = [["é" * 128, "label"]] + [[str(i), "sample"] for i in range(127)]
        bad = [sample | {"path": "/tmp/example"}, sample | {"mode": "phrase"},
               sample | {"reviewed": reviewed + [["extra", "pair"]]},
               sample | {"reviewed": [["é" * 129, "label"]]},
               sample | {"reviewed": [["text", "é" * 129]]},
               sample | {"reviewed": [["text"]]}, sample | {"reviewed": [query]},
               sample | {"queries": eight + [query]}, sample | {"queries": []},
               sample | {"queries": [query, query]}]
        for change in [{"text": "é" * 129}, {"scope": "different"}, {"stalls": True},
                       {"needs_human": 0}, {"id": ""}, {"id": "a" * 129}, {"path": "/tmp/x"}]:
            bad.append(sample | {"queries": [query | change]})
        maximum = sample | {"reviewed": reviewed, "queries": eight}
        oversized = sample | {"reviewed": [["x" * 256, "y" * 256]] * 128}
        _, *errors, too_big, good = run(*INIT, *(call(i, data, "route_consensus")
                                                for i, data in enumerate(bad, 1)),
                                        call(90, oversized, "route_consensus"),
                                        call(91, maximum, "route_consensus"))
        self.assertEqual(len(errors), len(bad))
        for row in errors:
            self.assertTrue(row["result"]["isError"])
            self.assertNotIn("structuredContent", row["result"])
        self.assertEqual(too_big["error"]["code"], -32600)
        self.assertEqual(len(good["result"]["structuredContent"]["decisions"]), 8)

    def test_discover_and_stateless_request(self):
        bad, discovery, wrong, key = run(
            request(1, "server/discover"),
            request(2, "server/discover", _meta=META),
            request(3, "tools/list", _meta=META | {"io.modelcontextprotocol/protocolVersion": "future"}),
            request(4, "tools/call", name="route_key", arguments={"mode": "exact", "text": "Hi!"},
                    _meta=META),
        )
        self.assertEqual(bad["error"]["code"], -32602)
        self.assertEqual(discovery["result"]["supportedVersions"], ["2026-07-28"])
        self.assertEqual(wrong["error"]["code"], -32022)
        self.assertEqual(key["result"]["resultType"], "complete")
        self.assertEqual(key["result"]["structuredContent"], {"key": "Hi!"})

    def test_key_utf8(self):
        _, *rows = run(*INIT, *(call(i, {"mode": "fold", "text": text}, "route_key")
                               for i, text in enumerate([" Hello\tTHERE. . !? ", "É☀ !", "é" * 2048], 1)))
        self.assertEqual([x["result"]["structuredContent"]["key"] for x in rows],
                         ["hello there", "É☀", "é" * 2048])

    def test_routes_and_independent_verifier(self):
        changes = [{}, {"mode": "exact"}, {"mode": "exact", "example": "Status?"},
                   {"needs_human": True}, {"stalls": 3}, {"stalls": 2, "missing": True},
                   {"conflict": True}, {"reviewed": False}, {"fresh": False},
                   {"scope": "demo:v2"}, {"example": ""}, {"label": ""}]
        _, *results = run(*INIT, *(call(i, BASE | change) for i, change in enumerate(changes, 1)))
        self.assertEqual(len(results), len(changes))
        for change, row in zip(changes, results):
            data = json.dumps({"op": "route", **BASE, **change}).encode()
            reference = subprocess.check_output([*PYTHON, SKILL, "verify"], input=data, timeout=5)
            result = row["result"]
            self.assertFalse(result["isError"], change)
            self.assertEqual(result["structuredContent"], json.loads(reference))
            self.assertEqual(json.loads(result["content"][0]["text"]), json.loads(reference))

    def test_invalid_arguments(self):
        bad = [None, [], {}, BASE | {"op": "route"}, BASE | {"path": "/tmp/example"},
               BASE | {"text": "?"}, BASE | {"example": "!"}, BASE | {"mode": "phrase"},
               BASE | {"reviewed": 1}, BASE | {"stalls": True}, BASE | {"stalls": 1.5},
               BASE | {"stalls": 1_000_001}, BASE | {"scope": ""}, BASE | {"text": "é" * 2049}]
        _, *results = run(*INIT, *(call(i, args) for i, args in enumerate(bad, 1)))
        self.assertEqual(len(results), len(bad))
        for data, row in zip(bad, results):
            self.assertTrue(row["result"]["isError"], data)
            self.assertNotIn("structuredContent", row["result"])

    def test_malformed_and_recovery(self):
        invalid = [b'{"a":0,"\\u0061":1}', b'"\\ud800"', b"NaN", b"1e999",
                   b"\xff", b"[" * 5000, b"x" * 140000]
        _, *errors, good = run(*INIT, *invalid, request(2, "ping"))
        self.assertEqual([r["error"]["code"] for r in errors], [-32700] * 6 + [-32600])
        self.assertEqual(good["result"], {})

    def test_protocol_errors(self):
        early, _, bad_id, unknown, method = run(
            call(1, BASE), *INIT, call(False, BASE), call(2, BASE, "arbitrary"),
            request(3, "resources/list"))
        self.assertEqual([row["error"]["code"] for row in [early, bad_id, unknown, method]],
                         [-32602, -32600, -32602, -32601])

    def test_rate_limit(self):
        _, *calls = run(*INIT, *(call(i, {}) for i in range(1, 62)))
        self.assertNotIn("Too many", calls[59]["result"]["content"][0]["text"])
        self.assertIn("Too many", calls[60]["result"]["content"][0]["text"])

    def test_skill_release(self):
        self.assertEqual(json.loads(subprocess.check_output([*PYTHON, SKILL, "demo"]))["passed"], 12)
        with zipfile.ZipFile(ROOT / "agensi" / "blood-route-skill-v0.2.0.zip") as archive:
            for name in ["SKILL.md", "scripts/route_verify.py"]:
                path = "blood-route-check/" + name
                self.assertEqual(archive.read(path), (ROOT / "agensi" / path).read_bytes())

    def test_fold_session_parity(self):
        """Check 11^4 tails, including separated terminal punctuation."""
        normalize = runpy.run_path(str(ROOT / "intent.py"))["normalize"]
        reference = runpy.run_path(str(SKILL))["normalize"]
        texts = ["HeLLo " + "".join(tail) for tail in product(" aA.\\!?\t\r\nÜ", repeat=4)]
        data = "".join(json.dumps({"op": "key", "text": s, "mode": "fold"}) + "\n"
                       for s in texts)
        reply = subprocess.check_output([ROOT / "cli" / "blood-route", "--session"],
                                        input=data.encode(), timeout=20)
        answers = reply.splitlines()
        self.assertEqual(len(answers), len(texts))
        for raw, answer in zip(texts, answers):
            expected = normalize(raw, "fold")
            self.assertEqual(normalize(expected, "fold"), expected, raw)
            self.assertEqual(reference(raw, "fold"), expected, raw)
            self.assertEqual(json.loads(answer), {"key": expected}, raw)


if __name__ == "__main__":
    unittest.main()

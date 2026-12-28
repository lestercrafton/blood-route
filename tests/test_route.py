"""Check policy precedence, session framing and evidence replay offline."""
from itertools import product
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pilot import blood, read, run

BASE = dict(op="route", mode="exact", text="check my order status",
            example="check my order status", label="orders", scope="A:v1",
            saved_scope="A:v1", reviewed=True, fresh=True, needs_human=False,
            missing=False, conflict=False, stalls=0)
CLI = ROOT / "cli/blood-route"

class Routing(unittest.TestCase):
    def test_priority(self):
        inputs, expected = [], []
        for mode, bits, stalls in product(("exact","fold","phrase"),product((False,True),repeat=7),(0,2,3,1000000)):
            human, missing, conflict, reviewed, fresh, same, hit = bits
            inputs.append(dict(BASE, mode=mode, needs_human=human, stalls=stalls,
                missing=missing, conflict=conflict, reviewed=reviewed, fresh=fresh,
                saved_scope="A:v1" if same else "A:v2", example=BASE["example"] if hit else "check my order statuses"))
            if human: dst,why="human","required"
            elif stalls >= 3: dst,why="human","stalled"
            elif missing: dst,why="fetch","missing"
            elif conflict: dst,why="human","conflict"
            elif not reviewed: dst,why="model","unreviewed"
            elif not fresh: dst,why="model","stale"
            elif not same: dst,why="model","scope"
            elif not hit: dst,why="model","miss"
            else: dst,why="local","match"
            expected.append(dict(route=dst,reason=why,label="orders" if dst=="local" else ""))
        self.assertEqual(blood(inputs), expected)

    def test_malformed(self):
        key = br'{"op":"key","mode":"exact","text":"hi"}'
        bad = [b"",b'{}',key+b'{}',key.replace(b'hi',br'\ud800'),
               key.replace(b'hi',br'\udc00'),key.replace(b'hi',b'\xff'),
               key[:-1]+br',"\u0074ext":"hi"}',key.replace(b'hi',b'x'*4097),
               key.replace(b'exact',b'new'),b'x'*65537,b'['*6000,
               key[:-1]+b',"extra":1}',key[:-1]+b',}',key.replace(b'"hi"',b'null')]
        for change in [dict(stalls=-1),dict(stalls=True),dict(stalls=1000001),dict(stalls=1.9),
                       dict(reviewed=1),dict(scope=""),dict(label="a"*257),dict(unknown="x")]:
            bad.append(json.dumps(dict(BASE,**change)).encode())
        for raw in bad:
            with self.subTest(raw=raw[:40]):
                p = subprocess.run([CLI],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                self.assertEqual(p.returncode,2)
                self.assertEqual(json.loads(p.stdout),{"error":"invalid"})
        session = b"\n".join(bad+[key,key.replace(b'hi',br'\ud83c\udf31')])
        out = subprocess.run([CLI,"--session"],input=session,stdout=subprocess.PIPE,check=True)
        self.assertEqual(list(map(json.loads,out.stdout.splitlines())),
                         [{"error":"invalid"}]*len(bad)+[{"key":"hi"},{"key":"🌱"}])

    def test_receipt(self):
        src = ROOT / "examples/orders.json"
        data = read(src)
        receipt = read(ROOT / "examples/receipt.json")
        self.assertEqual(run(data), receipt)
        data["reviewed"].pop()
        self.assertEqual(run(data)["decisions"][0]["route"],"model")
        data["queries"][0]["scope"]="other"
        with self.assertRaises(ValueError):
            run(data)
        receipt["decisions"][0]["label"]="changed"
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp)/"forged.json"
            local.write_text(json.dumps(receipt))
            p = subprocess.run([sys.executable,"-IB",ROOT/"pilot.py",src,"--verify",local],capture_output=True)
            self.assertEqual(p.returncode,2)
            self.assertIn(b"receipt mismatch",p.stderr)

if __name__ == "__main__":
    unittest.main()

"""Boundary tests for the stricter rule. Public datasets are not required."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pilot import read, run, blood
from consensus import Consensus, confidence

BASE=dict(op="route",mode="consensus",text="check delivery time",example="time check",label="status",
          scope="a",saved_scope="a",needs_human=False,fresh=True,missing=False,conflict=False,
          stalls=0,reviewed=True,support=10,least=2,votes=8,total=10,word_gap=100000,mixed_gap=100000)

class Limits(unittest.TestCase):
    def test_minimum(self):
        cases=[dict(support=9),dict(least=1),dict(votes=7),dict(votes=4,total=4),
               dict(word_gap=99999),dict(mixed_gap=99999),dict(label="oos"),
               dict(example="check times"),dict(example="time time")]
        res=blood([BASE]+[dict(BASE,**c) for c in cases])
        self.assertEqual(res[0],dict(route="local",reason="match",label="status"))
        for x in res[1:]:
            self.assertEqual((x["route"],x["label"]),("model",""))

    def test_false_evidence(self):
        invalid=[dict(BASE,word_gap=1000001), dict(BASE,least=-1),dict(BASE,total=7),
                 dict(BASE,votes=11),dict(BASE,support=True),dict(BASE,mixed_gap=0.2)]
        for name in ("support","least","votes","total","word_gap","mixed_gap"):
            invalid.append({k:v for k,v in BASE.items() if k!=name})
        raw=b"".join(json.dumps(r).encode()+b"\n" for r in invalid)
        rows=subprocess.check_output([ROOT/"cli/blood-route","--session"],input=raw).splitlines()
        self.assertEqual([json.loads(row) for row in rows],[{"error":"invalid"}]*len(invalid))

    def test_controls(self):
        cases=[dict(needs_human=True),dict(stalls=3),dict(conflict=True),dict(missing=True),
               dict(fresh=False),dict(saved_scope="b"),dict(reviewed=False)]
        res=blood([dict(BASE,**c) for c in cases])
        self.assertEqual([r["route"] for r in res],["human"]*3+["fetch"]+["model"]*3)
        self.assertFalse(any(r["label"] for r in res))

    def test_gap(self):
        scores={0:9,1:8,2:7,3:6,4:5,5:4}
        self.assertEqual(confidence(scores,[10]*6,10,["x"]*5+["y"],"x"),100000)
        scores[5]=5
        self.assertEqual(confidence(scores,[10]*6,10,["x"]*5+["y"],"x"),0)

    def test_batch(self):
        sample=read(ROOT/"examples/consensus.json")
        self.assertEqual(run(sample),read(ROOT/"examples/consensus-receipt.json"))
        sample["queries"][0]["text"]+=" unknownword"
        self.assertEqual(run(sample)["decisions"][0]["label"],"")
        example=sample["reviewed"][0]
        self.assertFalse(Consensus([example]*12).evidence("my order")["reviewed"])

if __name__=="__main__":
    unittest.main()

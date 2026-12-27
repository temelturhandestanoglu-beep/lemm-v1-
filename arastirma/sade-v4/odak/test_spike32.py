"""Pinion açık saçak tanısının çevrimdışı kontrolleri."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
S = SimpleNamespace(**runpy.run_path(str(D/"spike32.py")))


class Spike(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(S.OUT.read_text())
        cls.rows = cls.d["records"]

    def test_hashes(self):
        for k in (*S.PINS, "spike32.py"):
            self.assertEqual(self.d["pins"][k], S.P.digest(D/k))
        self.assertEqual(self.d["equal_bytes"], 8486*36)
        doc = json.loads((D/"evidence/rb31a_record.json").read_text())
        self.assertEqual(self.d["captured"], doc["files"]["alt"]["cases"][S.CASE]["pinion"])
        self.assertEqual(self.d["strength"], 3.)
        self.assertIn("LLVM 20.1.2", self.d["device"])

    def test_prediction(self):
        i = [0., 1., .25/255]
        v = S.predicted(i, [.3]*3, [.00001]*3)
        self.assertEqual(v["pass_scale"]["pinion"], [False, False, True])
        self.assertEqual(v["pass_scale"]["spindle"], [False]*3)
        self.assertEqual(v["pass_scale"]["capstan"], [False]*3)
        q = S.predicted([.2]*3, [.54]*3, [.18,.01,.015])
        for masks in q["pass_scale"].values():
            self.assertEqual(masks, [False]*3)

    def test_peaks(self):
        p = self.rows[0]
        self.assertEqual([p["x"],p["y"],p["index"]], [200,117,4484])
        for stats, expected in [(p["counts"],30), (self.d["twin_counts"],33)]:
            self.assertEqual(stats["V3"]["movement"], [expected])
            self.assertEqual(stats["capstan"]["movement"], [326])
            for method in ("pinion","shuttle","spindle"):
                self.assertEqual(stats[method]["residual"], [[37,0,1],[-1,0,0]])
                self.assertEqual(stats[method]["movement"], [1445])

    def test_rows(self):
        self.assertEqual(len(set(p["index"] for p in self.rows)), 33)
        for p in self.rows:
            for key in ("local", "counts"):
                for d in p[key].values():
                    self.assertEqual(d, S.S.measure([d["event"],d["control"]]))
            for j, frame in enumerate(p["frames"]):
                self.assertEqual(frame["frame"], 5+j)
                for side in ("event", "control"):
                    d = frame[side]
                    self.assertEqual(S.A.as_rgb8(d["output"]), p["counts"]["pinion"][side][j])
                    self.assertEqual(d["slot"], 1-j)
                    if d["available"]:
                        self.assertEqual(bool(d["accepted"]), d["test_max_code"] <= .5)
                    if d["goT"]:
                        np.testing.assert_allclose(d["second_transport"]["result"]["pinion"], d["nextT_raw"],
                                                   rtol=2e-6, atol=2e-7)

    def test_path(self):
        p = self.rows[0]
        a,b = p["frames"]
        e = a["event"]
        self.assertEqual([e[k] for k in ("flat","goT","available","accepted","paired","trust","corrected")],
                         [1,1,1,0,0,0,0])
        self.assertEqual(e["neighbour"],e["x"])
        self.assertAlmostEqual(e["test_max_code"],6.171309,places=6)
        for label in ("first_transport","second_transport"):
            t = e[label]["pass_scale"]
            self.assertEqual([t[k][0] for k in ("pinion","spindle","capstan")], [True,True,False])
        np.testing.assert_allclose([255*e[k][0] for k in ("input","g_fresh","dT","nextT","o","output")],
                                   [1.652699,.804462,8.591536,12.023920,39.603493,40.847877], atol=1e-6)
        self.assertEqual(b["event"]["g_fresh"],b["control"]["g_fresh"])
        self.assertEqual([f["control"]["goT"] for f in (a,b)], [0,0])
        self.assertEqual([p["local"][k]["movement"][0] for k in ("guard_first","guard_second","guard")],
                         [580,786,326])

    def test_sign_diagnostic(self):
        changes = {False: [], True: []}
        for r in self.rows:
            e=r["frames"][0]["event"]
            if e["guard_mask"][0]:
                opposite=(e["input"][0]-e["x"][0])*e["g_fresh"][0]<0
                changes[opposite].append(r["local"]["guard"]["movement"][0] -
                                         r["counts"]["pinion"]["movement"][0])
        self.assertEqual(changes,{True: [-1119,0,-1,0],False: [0,146]})


if __name__=="__main__":
    unittest.main()

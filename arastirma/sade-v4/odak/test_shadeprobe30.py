"""Gölge tanısı için aygıtsız adres, ara değişken ve eş hata doğrulaması."""
import copy
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

import numpy as np

D = Path(__file__).resolve().parent
S = SimpleNamespace(**runpy.run_path(str(D/"shadeprobe30.py")))


class Shade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(S.OUT.read_text())
        cls.rows = cls.doc["records"]

    def test_identity(self):
        for name in (*S.PINS, "shadeprobe30.py"):
            self.assertEqual(self.doc["pins"][name], S.P.digest(D/name))
        self.assertEqual(self.doc["strength"], 3.)
        self.assertEqual(self.doc["frames"], 80)
        self.assertEqual(self.doc["equal_bytes"], 9101*36)
        self.assertIn("LLVM 20.1.2", self.doc["device"])
        doc = json.loads((D/"evidence/fener28a_score.json").read_text())
        self.assertEqual(doc["files"]["alt"]["cases"][S.CASE]["shuttle"], self.doc["captured"])

    def test_layout(self):
        v = np.zeros((2, 20, 2, 57, 90), "<f4")
        v[:, 1:, 0, :, 0] = 123.25
        v[1, 7, 1, 42, 37] = -0.0625
        packed = v.reshape(2, 20, 2, 57, 30, 3).view(np.uint8)
        packed = packed.reshape(2, 20, 2, 57, 30, 3, 4).swapaxes(-2, -1).copy()
        np.testing.assert_array_equal(S.decode(packed.tobytes()), v)
        packed[1, 7, 0, 42, 0, 2, 0] ^= 1
        with self.assertRaises(ValueError):
            S.decode(packed.tobytes())

    def test_sites(self):
        xyz = S.L.coordinates(S.CASE)
        self.assertEqual(len({p["index"] for p in self.rows}), 57)
        self.assertEqual(self.rows[0]["index"], 7046)
        self.assertGreaterEqual(int(xyz[:, 1].min()), S.START+2*S.ROWS)
        for p in self.rows:
            self.assertEqual(xyz[p["index"]].tolist(), [p["x"], p["y"], 6])
            for t, slot in zip(p["frames"], (0, 1, 0), strict=True):
                for label in ("event", "control"):
                    v = t[label]
                    self.assertEqual(S.A.as_rgb8(v["x"]), t["rgb"])
                    self.assertEqual(v["slot"], slot)
                    self.assertEqual(S.A.as_rgb8(v["output"]), v["rgb8"])
                    S.carry_check(v)
            for entry in (*p["counts"].values(), *p["diagnostics"].values()):
                self.assertEqual(S.measure([entry["event"], entry["control"]]), entry)

    def test_pulse(self):
        p = self.rows[0]
        self.assertEqual([t["rgb"] for t in p["frames"]], [[55,51,45], [16,15,13], [55,51,45]])
        self.assertEqual(p["counts"]["shuttle"]["residual"], [[-1,0,1], [38,0,1], [-1,0,0]])
        self.assertEqual(p["counts"]["shuttle"]["movement"], [1521,1522])
        self.assertEqual(p["counts"]["V3"]["movement"], [25,33])
        self.assertEqual(p["counts"]["shuttle"]["chroma"][1], 1445)
        self.assertEqual(p["counts"]["V3"]["chroma"][1], 17)

    def test_transport(self):
        pulse = self.rows[0]["frames"][1]
        for source in ("event", "control"):
            v = pulse[source]
            self.assertEqual(v["inputT"][0], 0.)
            self.assertEqual([v[k] for k in ("goT", "flat", "trust", "accepted", "available")], [1,1,0,0,0])
            self.assertEqual(v["guard_mask"], [1,0,0])
            self.assertTrue(np.all(np.abs(v["obsT"]) <= v["normT"]))
        self.assertEqual(pulse["control"]["gainL"][0], 0.)
        v = copy.deepcopy(pulse["event"])
        self.assertAlmostEqual(v["gainL"][0], .89918375)
        v["dT"][0] = 0.
        with self.assertRaises(ValueError):
            S.carry_check(v)

    def test_local_checks(self):
        d = self.rows[0]["diagnostics"]
        self.assertEqual(d["guard_first"]["movement"], [145,146])
        self.assertEqual(d["guard_second"]["movement"], [363,362])
        self.assertEqual(d["guard"]["movement"], [3,2])
        self.assertEqual(d["twice_middle_only"]["movement"], [2,1])
        self.assertEqual(sum(p["counts"]["shuttle"]["movement"] != p["diagnostics"]["guard"]["movement"]
                             for p in self.rows), 1)
        self.assertEqual(sum(p["counts"]["shuttle"]["movement"][1] <
                             p["diagnostics"]["twice_middle_only"]["movement"][1] for p in self.rows), 3)


if __name__ == "__main__":
    unittest.main()

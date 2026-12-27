"""Sabit tanı kaydının ve alan çözümünün çevrimdışı sınamaları."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

import numpy as np

D = Path(__file__).resolve().parent
T = SimpleNamespace(**runpy.run_path(str(D/"dyeprobe29.py")))


class DyeProbeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(T.RECORD.read_text())

    def test_pins(self):
        for name in (*T.SOURCES, "dyeprobe29.py"):
            self.assertEqual(self.doc["pins"][name], T.P.digest(D/name), name)
        self.assertEqual(self.doc["fields"], T.FIELD)
        self.assertEqual(sum(v["equal_bytes"] for v in self.doc["cases"].values()), 610920)
        self.assertIn("LLVM 20.1.2", self.doc["device"])

    def test_packing(self):
        values = np.arange(2*12*T.N*90, dtype="<f4").reshape(2, 12, T.N, 90)
        values[:, 1:, :, 0] = 123.25
        values[0, 2, 3, 49] = -.001953125
        packed = values.reshape(2, 12, T.N, 30, 3).view(np.uint8)
        packed = packed.reshape(2, 12, T.N, 30, 3, 4).swapaxes(-1, -2).copy()
        np.testing.assert_array_equal(T.decode(packed.tobytes()), values)
        packed[1, 2, 3, 0, 0, 0] ^= 1
        with self.assertRaises(ValueError):
            T.decode(packed.tobytes())

    def test_signed(self):
        v = T.transition(np.array([[[255, 0, 3], [0, 255, 4]], [[0, 7, 8], [255, 6, 7]]], dtype=np.uint8))
        self.assertEqual(v["scene"], 510)
        self.assertEqual(v["gap"], 766)
        self.assertEqual(v["movement"], 510**2+256**2+2**2)

    def test_addresses(self):
        xyz = T.F.coordinates(T.CASE)
        sets = T.F.groups(T.CASE)
        sets.update(T.C.neighbours_inlay(xyz, sets["base"]))
        for net, v in self.doc["cases"].items():
            rows = v["records"]
            self.assertEqual(len(set(r["index"] for r in rows)), T.N)
            for r in rows:
                i = r["index"]
                self.assertEqual([r["x"], r["y"], r["start"]], xyz[i].tolist())
                self.assertEqual([k for k, g in sets.items() if g[i]], r["masks"])
                self.assertEqual(r["jump"], r["V3"]["scene"] == 0 and r["shuttle"]["scene"] > 1)
                self.assertEqual(r["shuttle"]["clean"], 0)
                for offset, step in enumerate(r["steps"]):
                    e, c = step["event"], step["clean"]
                    self.assertEqual(step["frame"], r["start"]+offset)
                    self.assertEqual(step["errors"], T.error(e, c))
                    for a in (e, c):
                        self.assertEqual(a["slot"], step["frame"] % 2)
                        self.assertEqual(a["input"], a["g_into"] if a["slot"] else a["x"])
                        self.assertEqual(a["g_shown"+str(a["slot"])], a["g_fresh"])
                        self.assertEqual(a["rgb8"], T.as_rgb8(a["output"]))
                        self.assertEqual(a["pf"] is None, bool(a["goT"] or a["g_new"] <= 0))
                        self.assertEqual(a["rhoC"] is None, not a["corrected"])
            self.assertEqual(T.group(rows[:25]), v["summary"]["patch"])
            self.assertEqual(T.group(rows[25:73]), v["summary"]["two"])
            self.assertEqual(T.group(rows[73:97]), v["summary"]["island_inner"])

    def test_patch(self):
        for net, v in self.doc["cases"].items():
            rows = v["records"][:25]
            self.assertEqual({(r["x"], r["y"], r["start"]) for r in rows},
                             {(x, y, 4) for x in range(156, 161) for y in range(97, 102)})
            self.assertEqual(v["summary"]["patch"]["movement"],
                             ({"V3": 402, "shuttle": 4481} if net == "base" else {"V3": 2065, "shuttle": 5605}))
            for r in rows:
                a, b = r["steps"]
                self.assertGreater(a["event"]["v4_gap"], 0)
                self.assertEqual(a["event"]["g_fresh"], a["clean"]["g_fresh"])
                self.assertEqual(a["event"]["goT"] + a["event"]["corrected"], 0)
                self.assertEqual(b["event"]["trust"], 1)
                self.assertEqual(b["event"]["output"], b["clean"]["output"])

    def test_phase(self):
        for net, v in self.doc["cases"].items():
            q = v["summary"]
            self.assertEqual(q["two"]["jumps"], 11 if net == "base" else 21)
            self.assertEqual(q["island_inner"]["jumps"], 0 if net == "base" else 1)
            for phase in (0, 1):
                a, b = q["two_"+str(phase)]["ages"]
                self.assertEqual(a["equal"]["g_fresh"], 24*(1-phase))
                self.assertEqual(b["equal"]["g_fresh"], 24)
                self.assertEqual(b["equal"]["g_both"], 24*(1-phase))
                self.assertEqual(b["equal"]["output"], 2*(1-phase))
                self.assertEqual(a["event"]["counts"]["wall"], 24)
                self.assertLess(q["two_"+str(phase)]["transfer"]["event"]["max_code"], .004)


if __name__ == "__main__":
    unittest.main()

"""Fren maskesi, eski belgenin bütünlüğü ve varsa 37 kaydı."""
import copy
import unittest

import numpy as np

import brakecheck37 as c


class Brakes(unittest.TestCase):
    def test_direct(self):
        # Üç merkez. İkincisinin girdisi değişiyor, son yaşta fren yok.
        ref = np.zeros((2, 3, 3, 3), dtype=np.uint8)
        ref[0, 1, 1] = 4
        p = np.zeros_like(ref)
        p[0, 1, 0, 0] = 3
        p[:, 1, 2, 2] = 2
        p[:, 2] = 255
        p[0, 2, :, 0] = 0
        g = dict(brake=np.array([[1, 1, 1], [0, 0, 0]], bool), dark=np.array([1, 1, 0], bool),
                 same=np.array([[1, 0, 1], [1, 1, 1]], bool), view=np.array([0, 5, 7, 7]),
                 xyz=np.array([[10, 5, 1], [14, 8, 1], [12, 7, 1]]), t=np.array([[1]*3, [2]*3]))
        out = c.compare(p, ref, g)
        all_ = out["braking"]["counts"]
        self.assertEqual([all_[k] for k in ("n", "loss", "gain", "delta", "also_clean")], [3, 9, 48, -39, 1])
        self.assertEqual([all_[s + "_jump"] for s in c.b.SIDES], [2, 1, 1])
        self.assertEqual(out["braking"]["peaks"]["gain"]["x"], 14)
        dark = out["dark_same"]
        self.assertEqual([dark["counts"][k] for k in ("n", "delta", "scene_jump", "also_clean")], [1, 9, 1, 0])
        self.assertIsNone(dark["peaks"]["gain"])
        self.assertEqual(dark["peaks"]["scene_added"]["screen_x"], [5, 3])

    def test_bytes(self):
        with self.assertRaisesRegex(ValueError, "bayt"):
            c.analyse(dict(mast=np.zeros(1), spar=np.ones(1)), None, None)

    def test_old_and_new(self):
        methods = {"mast": 3, "V3": 9}
        older = dict(extension=c.PINS["brakecheck35.py"],
                     source={"35a": {"live": ["V3", *c.EXTRA["35a"]]}}, records={"a": {"points": [methods]}})
        doc = copy.deepcopy(older)
        doc["source"].update({tag: {"live": ["V3", *names]} for tag, names in c.EXTRA.items()})
        q = doc["records"]["a"]["points"][0]
        q.update(dict.fromkeys(c.NEW, 3))
        c.check(doc, older)
        q["spar"] = 2
        with self.assertRaisesRegex(ValueError, "Spar"):
            c.check(doc, older)
        q["spar"] = 3
        q["V3"] = 8
        with self.assertRaisesRegex(ValueError, "mast35"):
            c.check(doc, older)
        q["V3"] = 9
        doc["source"]["37a"]["live"].reverse()
        with self.assertRaisesRegex(ValueError, "37a"):
            c.check(doc, older)

    @unittest.skipUnless(c.OUT.exists(), "37 kaydı henüz üretilmedi")
    def test_saved(self):
        doc = c.R.read(c.OUT)
        self.assertEqual(doc.pop("lineage"), c.PINS)
        for name, pin in c.PINS.items():
            c.R.verify(c.b.D / name, pin)
        c.R.verify(c.b.D / "brakecheck37.py", doc["extension"])
        c.check(doc, c.R.read(c.b.E / "mast35brake.json"))
        for tag in c.EXTRA:
            for k in ("record", "score"):
                c.R.verify(c.b.E / f"harbor{tag}_{k}.json", doc["source"][tag][k])
        self.assertEqual(tuple(doc["records"]), c.b.CASES)
        for row in doc["records"].values():
            for name in c.EXTRA["37a"]:
                self.assertEqual(row["vs_v3"][name], row["vs_v3"]["spar"])
        earlier, latest = (c.R.read(c.b.E / f"harbor{tag}_score.json")["records"] for tag in ("36a", "37a"))
        for name in c.EXTRA["37a"]:
            differing = {k for k, r in earlier.items() if r["sha"]["spar"] != latest[k]["sha"][name]}
            self.assertEqual(differing, {k for k in c.b.CASES if "/shade/" in k})
        for phase in c.PHASES:
            totals = doc["totals"]["all"][phase]
            self.assertEqual(totals, c.b.combine(doc["records"], c.b.CASES, phase))
            for name in c.FOCUS:
                values = [z["vs_v3"][name][phase] for z in doc["records"].values()]
                self.assertEqual(sum(v["counts"]["delta"] for v in values),
                                 totals[name]["energy"] - totals["V3"]["energy"])
                for v in values:
                    q = v["counts"]
                    self.assertEqual(q["delta"], q["loss"] - q["gain"])
                    for side in c.b.SIDES:
                        self.assertEqual(q[side + "_added"], q[side + "_jump"])
                    for metric in ("gain", "loss", "energy"):
                        peak = v["peaks"][metric]
                        self.assertEqual(peak is None, q[metric] == 0)
                        if peak:
                            self.assertLessEqual(peak["value"], q[metric])
                            self.assertTrue(peak["braking"])
                            if phase == "dark_same":
                                self.assertTrue(peak["dark"] and peak["same_input"])


if __name__ == "__main__":
    unittest.main()

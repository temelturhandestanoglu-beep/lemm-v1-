"""CPU sınamaları. Grafik aygıtını başlatmaz."""
import importlib.util
import json
from pathlib import Path
import unittest
import numpy as np

spec = importlib.util.spec_from_file_location("brake_local", Path(__file__).with_name("brake28.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class Brake28(unittest.TestCase):
    def test_position(self):
        xyz = np.array([[10, 11, 5], [10, 12, 6]])
        src = np.zeros((6, 2, 3), np.uint8)
        a = {k: np.stack([src, src]) for k in b.METHODS}
        a["tenon"][0, 0, :, 0] = 2
        z = b.observe(xyz, a, src)
        self.assertEqual(z["tenon"][0].tolist(), [True, True])
        self.assertEqual(z["stop"][0].tolist(), [False, True])
        self.assertEqual(int(z["return"].sum()), 2)
        a["tenon"][1] = a["tenon"][0]
        z = b.observe(xyz, a, src)
        self.assertEqual(int(z["bare_big"].sum()), 2)
        self.assertFalse(z["residual_big"].any())

    def test_types(self):
        for motion in b.P.EVENTS:
            case = "inlay/"+motion
            xyz, baseline = b.P.coordinates(case), b.P.groups(case)["base"]
            masks = b.neighbours_inlay(xyz, baseline)
            np.testing.assert_array_equal(sum(v.astype(int) for k, v in masks.items() if k.startswith("island")), baseline)
            np.testing.assert_array_equal(sum(v.astype(int) for k, v in masks.items() if k.startswith("two_")),
                                          masks["island_two"])
            self.assertFalse(masks["island_one"].any())

    def test_evidence(self):
        d = json.loads((b.E/"brake28.json").read_text())
        self.assertEqual(d["pins"], b.ARCHIVE)
        for name, h in d["sources"].items():
            self.assertEqual(b.O.digest(b.D/name), h)
        self.assertEqual(b.aggregate(d["cases"]), d["summary"])
        self.assertEqual(len(d["cases"]), 12)
        for row in d["cases"].values():
            summary = row["summary"]
            self.assertEqual(b.O.total(list(row["starts"].values())), summary)
            self.assertEqual(b.O.total([row["groups"][k] for k in row["underlying"]]), summary)
            for method in ("tenon", "rivet", "filament"):
                self.assertEqual(sum(row["by_frame"][method]), sum(summary[method]))
            self.assertEqual(sum(summary["stop"]), sum(row["by_frame"]["tenon"][7:]))
            self.assertEqual(summary["tenon"], summary["residual_big"])
            self.assertEqual(sum(summary["bare_any"]), 0)
            self.assertEqual(summary["tenon"][0], summary["rivet"][0])
            self.assertEqual(summary["tenon"][0], summary["filament"][0])
            self.assertEqual(summary["added"][0]+summary["gone"][0], 0)
            for key in ("jump", "jump_total"):
                p = row["peaks"][key]
                self.assertLessEqual(p["value"], 25 if key=="jump" else 125)
        self.assertEqual(d["summary"]["all"]["tenon"], [3258, 1865, 255, 10, 4])
        self.assertEqual(d["summary"]["peaks"]["movement"]["increase"]["delta"], 4079)

    def test_cohort(self):
        y, x = np.mgrid[10:15, 80:85]
        xyz = np.column_stack([x.ravel(), y.ravel(), np.full(25, 4)])
        boxes = b.R.windows(xyz)
        e = np.zeros((5, 25), np.int32)
        e[0] = 2
        h = b.R.extremes(np.zeros_like(e), e, xyz, boxes)["patch"]
        self.assertEqual(h, dict(x=82, y=12, age=2, frame=5, delta=50, v3=0, value=50))
        xyz[0, 2] += 1
        self.assertEqual(len(b.R.windows(xyz)), 0)


if __name__ == "__main__":
    unittest.main()

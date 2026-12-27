"""Depo ve bağımsız paket için sentetik sınamalar."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location("yanki_dev", Path(__file__).with_name("replaydev26.py"))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class ReplayDev26(unittest.TestCase):
    def test_signed(self):
        p = np.zeros((2, 6, 1, 3), np.uint8)
        p[0, 0, 0, 0] = p[1, 1, 0, 0] = 255
        f, scene, _ = r.signals(p)
        self.assertEqual(int(f["movement"][0, 0]), 510**2)
        self.assertEqual(int(f["cross"][0, 0]), 255)
        self.assertEqual(int(scene[0, 0]), 255)
        self.assertEqual(int(f["away"][0, 0]), 255)

    def test_colour_only_on_event(self):
        p = np.zeros((2, 6, 1, 3), np.uint8)
        p[:, 1:, 0, 2] = 3
        f, c, _ = r.signals(p)
        self.assertEqual(int(f["chroma"].sum()), 0)
        xyz = np.array([[2, 3, 4]])
        n = r.jumps(xyz, np.zeros_like(c), c)
        self.assertEqual(n["new"], [1, 0, 0, 0, 0])
        self.assertEqual(n["worst"], dict(x=2, y=3, age=2, frame=5, peak=3))
        self.assertIsNone(r.jumps(xyz, c, c)["worst"])
        self.assertIsNone(r.jumps(xyz, np.zeros_like(c), c//3)["worst"])

    def test_geometry(self):
        y, x = np.mgrid[6:11, 8:13]
        xyz = np.column_stack([x.ravel(), y.ravel(), np.full(25, 2)])
        groups, box, edges = r.geometry(xyz)
        self.assertEqual((len(groups), len(box), len(edges)), (1, 9, 40))
        baseline = np.zeros((5, 25), np.int32)
        test = baseline.copy()
        test[3] += 4
        hit = r.extreme(baseline, test, xyz, groups)["patch"]
        self.assertEqual(hit, dict(x=10, y=8, age=5, frame=6, v3=0, delta=100, value=100))
        xyz[0, 2] += 1
        self.assertFalse(r.geometry(xyz)[0])

    def test_selection(self):
        self.assertEqual(r.METHODS, ("V3", "variance", "bridge", "relay", "cadence", "witness", "echo"))
        self.assertEqual(sum(r.OLD.values()) + sum(r.CAM.values()), 143200)
        for name, pin in r.PINS.items():
            root = Path(__file__).resolve().parent
            original = root / "evidence" / (name + ".json")
            if original.exists():
                selected = r.subset(r.json.loads(r.checked(original, pin)))
                self.assertEqual(r.digest(selected), r.EXTRACTED[name])
            else:
                selected = r.checked(root / (name + ".json"), r.EXTRACTED[name])
            for rec in r.json.loads(selected)["records"].values():
                self.assertEqual(set(rec["sha"]), set(r.METHODS))


if __name__ == "__main__":
    unittest.main()

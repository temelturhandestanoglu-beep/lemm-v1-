"""RGB tamsayı alt sınırının sayımı ve Harbor özetinin çapraz kontrolleri."""
from itertools import product
import json
import unittest

import numpy as np

import brakecolour39 as C


class BrakeColour(unittest.TestCase):
    def test_exhaustive(self):
        # Küçük bir kod kutusunun tamamında tüm olası RGB adımları.
        maximum = 3
        targets = np.array(list(product(range(-maximum, maximum+1), repeat=3)), np.int32)
        safe = targets[C.P.peak(C.P.chroma(targets)) <= 1]
        def brute(steps):
            return np.min(((targets[:, None]-steps[None])**2).sum(-1), axis=1)
        np.testing.assert_array_equal(C.floor_rgb(targets, maximum=maximum), brute(safe))
        for left in product(range(maximum+1), repeat=3):
            ok = ((safe+left >= 0) & (safe+left <= maximum)).all(1)
            actual = C.floor_rgb(targets, np.tile(left, (len(targets), 1)), maximum)
            np.testing.assert_array_equal(actual, brute(safe[ok]))

    def test_bounds_and_endpoint(self):
        x = np.array([[255, -255, 255], [-2, -2, -2], [1, 0, 1]], np.int32)
        free = C.floor_rgb(x)
        fixed = C.floor_rgb(x, np.zeros_like(x))
        self.assertTrue(np.all(free <= fixed))
        self.assertGreater(free[0], 255**2)
        self.assertEqual(free[1:].tolist(), [0, 0])
        self.assertEqual(fixed[1:].tolist(), [12, 0])
        with self.assertRaises(ValueError):
            C.floor_rgb(x+1)

    def test_signal_classes(self):
        v = np.full((6, 2, 2, 3), 10, np.uint8)
        p = v.copy()
        p[:, 0, 1, 0] += np.array([3, 3, 5, 2, 0, 5], np.uint8)
        p[:, 1, 1, 0] += np.array([3, 0, 2, 1, 4, 2], np.uint8)
        v[-1, 0, 1, 2] += 1
        groups, nums = C.classify(v, p)
        for k, name in enumerate(("clean_only", "residual_only", "both", "combined")):
            self.assertEqual(np.flatnonzero(groups[name]).tolist(), [k])
        self.assertEqual(np.flatnonzero(groups["both_clean"]).tolist(), [0, 2, 4])
        self.assertEqual(nums["energy"].tolist(), [0, 9, 9, 1, 16, 9])
        self.assertTrue(groups["identical"][0])
        self.assertTrue(groups["floor_over_v3"][0])
        self.assertFalse(groups["hit"][-1])

    def test_right_end(self):
        v = np.zeros((2, 2, 2, 3), np.uint8)
        a = v.copy()
        a[0, 0, 0, 0] = 3
        a[1, 1, 1, 1] = 3
        m, n = C.classify(v, a)
        self.assertEqual(m["current_clean"].tolist(), [True, True])
        self.assertEqual(m["both_clean"].tolist(), [False, True])
        self.assertEqual(n["current_clean_energy"].tolist(), [9, 0])

    def test_evidence(self):
        doc = json.loads(C.OUT.read_bytes())
        for k, pin in doc["sources"].items():
            self.assertEqual(C.R.digest(C.D/k), pin)
        old = C.R.read(C.b.E/"ballast37brake.json")
        for name, item in doc["methods"].items():
            z = old["totals"]["all"]["dark_same"][name]
            for key, old_key in (("stable", "scene_stable"), ("n", "n"), ("energy", "energy"),
                                  ("hit", "scene_jump"), ("clean_and_hit", "also_clean")):
                self.assertEqual(item["all"][key], z[old_key])
            for group in item["by"].values():
                for key in item["all"]:
                    self.assertEqual(sum(v[key] for v in group.values()), item["all"][key])
            for group in (item["classes"], *item["among_jumps"].values()):
                for key in item["jumps"]:
                    self.assertEqual(sum(v[key] for v in group.values()), item["jumps"][key])
            for side, choices in item["instead"].items():
                self.assertEqual(choices["kept"]["n"]+choices["gone"]["n"], z["scene_jump"])
                self.assertEqual(choices["kept"]["n"]+choices["added"]["n"], item["all"][side])


if __name__ == "__main__":
    unittest.main()

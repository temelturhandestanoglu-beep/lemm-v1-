"""No device, model, capture or candidate calls. Check all rendered input planes."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

import numpy as np

B = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("blind26.py"))))
PIN = "fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0"


class Blind26(unittest.TestCase):
    def test_cpu_fixture(self):
        self.assertEqual(sha256(B.RECORD.read_bytes()).hexdigest(), PIN)
        doc = B.check()
        self.assertEqual(doc, json.loads(B.RECORD.read_bytes()))
        self.assertEqual((doc["unique_centers"], doc["centers"], doc["paired_observations"],
                          doc["bytes_per_method"], doc["frames_per_method"]),
                         (8486, 67888, 407328, 2443968, 192))
        signatures = [c["frames_sha256"] for c in doc["cases"].values()]
        self.assertEqual(len({s["event"] for s in signatures}), 8)
        self.assertEqual(len({s["control"] for s in signatures}), 2)

    def test_host_isolation(self):
        src = B.harness()
        self.assertIn('frames==192*count', src)
        self.assertIn('frames 8 scenes 0 locked', src)
        self.assertIn('run(gpu,net,tap,argv[id+2],3,front,true)', src)
        self.assertIn('equalInputs(ref,scene);equalInputs(bare,wall);', src)
        self.assertNotIn('Gpu gpu', B.harness(cpu=True))
        self.assertNotIn('lab.inc', B.harness(cpu=True))
        self.assertNotIn('warm_near', B.P.harness())
        self.assertNotIn('counter', src)

    def test_aligned_interior_and_groups(self):
        origin = B.coordinates(B.CASES[0])
        reference = B.groups(B.CASES[0])
        self.assertTrue((np.diff(origin[:, 1]*B.W+origin[:, 0]) > 0).all())
        self.assertEqual(np.bincount(origin[:, 2])[1:].tolist(), [1388, 722, 665, 1846, 2470, 1395])
        for case in B.CASES:
            e = B.parts(case)[1]
            np.testing.assert_array_equal(B.coordinates(case), origin+(*B.offset(e), 0))
            g = B.groups(case)
            self.assertTrue(all(v.any() for v in g.values()))
            for keys in (("near", "far"), ("thin", "partial", "solid"), ("even", "odd"),
                         ("flat", "gaps", "wire", "blue", "red")):
                self.assertTrue((np.stack([g[k] for k in keys]).sum(0) == 1).all())
            for name, v in g.items():
                np.testing.assert_array_equal(v, reference[name])
            self.assertEqual([int(g[k].sum()) for k in ("group_change", "thin", "mixed", "occluded",
                              "would_swap", "would_bias", "flat", "wire")],
                             [5120, 1525, 209, 134, 1070, 2434, 2068, 1084])

    def test_supersampling_and_reveal(self):
        b = B.canonical()
        a, c = b & 31, (b >> 5) & 31
        self.assertTrue(((a+c) <= 16).all())
        self.assertTrue(((a+c > 0) == (b > 0)).all())
        self.assertEqual(np.unique(a+c).tolist(), list(range(17)))
        self.assertFalse(B.layers("offset")[:, :, 330:].any())
        # Independent forward scan. No later re-occlusion in the patch is allowed.
        starts = np.zeros((B.H, B.W), int)
        for t in range(1, 7):
            y, x = np.nonzero((b[t-1] > 0) & (b[t] == 0))
            future = b[t:].any(0)
            good = np.ones(len(x), bool)
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    good &= ~future[y+dy, x+dx]
            starts[y[good], x[good]] = t
        y, x = np.nonzero(starts)
        np.testing.assert_array_equal(np.column_stack((x, y, starts[y, x])), B.coordinates("cool_near/clear"))

    def test_translation_and_palette(self):
        luma = np.array((2126, 7152, 722))
        self.assertEqual(int((B.PALETTE[0]-B.PALETTE[1]) @ luma), 0)
        tile, labels = B.wall()
        self.assertEqual(len(np.unique(tile[labels >= 3] @ luma)), 1)
        for t in range(12):
            cold = B.planes("cool_near/clear", t)
            warm = B.planes("warm_near/clear", t)
            for path in ("clear", "jitter"):
                first = warm if path == "clear" else B.planes("warm_near/jitter", t)
                moved = B.planes("warm_near/"+("offset" if path == "clear" else "jitter_offset"), t)
                for src, dst in zip(first, moved, strict=True):
                    np.testing.assert_array_equal(dst, np.roll(src, (5, 7), axis=(0, 1)))
            for k in (1, 2):
                np.testing.assert_array_equal(warm[k], cold[k])
            different = (warm[0] != cold[0]).any(-1)
            bits = B.canonical()[t]
            np.testing.assert_array_equal(different, (bits & 31) != ((bits >> 5) & 31))
            self.assertTrue((abs((warm[0][:, :, :3].astype(int)-cold[0][:, :, :3]) @ luma) <= 10000).all())

    def test_motion_twins(self):
        for t in range(12):
            clear = B.planes("warm_near/clear", t)
            bad = B.planes("warm_near/jitter", t)
            np.testing.assert_array_equal(clear[0], bad[0])
            np.testing.assert_array_equal(clear[2], bad[2])
            covered = B.canonical()[t] != 0
            self.assertFalse(clear[1][~covered].any())
            wrong, bias = B.corruption(B.X, B.Y, t)
            np.testing.assert_array_equal((clear[1] != bad[1]).any(-1), covered & (wrong | bias))
            if 1 <= t <= 6:
                delta = (B.POS[t-1]-B.POS[t])*.25
                self.assertTrue((clear[1][covered] % 1 != 0).any())
                for k, depth in enumerate((.25, .5625)):
                    m = clear[2] == depth
                    self.assertTrue((clear[1][m] == delta[k]).all())
                    self.assertTrue((bad[1][m & wrong] == delta[1-k]).all())
            else:
                self.assertFalse(clear[1].any())
            if t > 6:
                np.testing.assert_array_equal(clear[0], B.planes("warm_near/clear", 6)[0])
        with self.assertRaises(ValueError):
            B.planes("warm_near/clear", 12)
        with self.assertRaises(ValueError):
            B.groups("warm_near/nonsense")


if __name__ == "__main__":
    unittest.main()

"""CPU-only tests for paired reveals, input fidelity and binary address mapping."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import tempfile
import unittest

import numpy as np

P = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("phaseveil.py"))))
PIN = "a0a2e19d909a5994bb2caddcb501b1c1b30bc7dd622064c4031f9fd76d5e447d"


class Phaseveil(unittest.TestCase):
    def test_cpp_roundtrip(self):
        self.assertEqual(sha256(P.RECORD.read_bytes()).hexdigest(), PIN)
        doc = P.check()
        self.assertEqual(doc, json.loads(P.RECORD.read_text()))
        self.assertEqual((doc["centers"], doc["paired_observations"], doc["frames_per_method"],
                          doc["bytes_per_method"]), (39066, 234396, 144, 1406376))
        frames = [v["frames_sha256"] for v in doc["cases"].values()]
        self.assertEqual(len({v["event"] for v in frames}), 6)
        self.assertEqual(len({v["control"] for v in frames}), 3)
        for i in (0, 2, 4):
            self.assertEqual(frames[i]["control"], frames[i+1]["control"])

    def test_exhaustive_reveal(self):
        # Independent forward scan. Exclude any later occluder from the patch.
        for event, starts in zip(P.EVENTS, ([208, 203, 329, 1303, 3167, 3275],
                                           [937, 950, 520, 611, 798, 721]), strict=True):
            bits = P.layers(event)
            actual = P.coordinates("step/"+event)
            self.assertEqual(np.bincount(actual[:, 2])[1:].tolist(), starts)
            self.assertTrue(np.all(np.diff(actual[:, 0]+P.W*actual[:, 1]) > 0))
            want = np.zeros((P.H, P.W), int)
            for t in range(1, 7):
                y, x = np.nonzero((bits[t-1] != 0) & (bits[t] == 0))
                self.assertTrue(((x >= 5) & (x < P.W-5) & (y >= 5) & (y < P.H-5)).all())
                future = bits[t:].any(0)
                keep = np.ones(x.shape, bool)
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        keep &= ~future[y+dy, x+dx]
                want[y[keep], x[keep]] = t
            y, x = np.nonzero(want)
            np.testing.assert_array_equal(actual, np.column_stack((x, y, want[y, x])))

    def test_motion_and_depth(self):
        tile = P.background("step")[0]
        for event in P.EVENTS:
            bits, centers = P.layers(event), P.centers(event)
            self.assertFalse(bits[:, :, 330:].any())
            self.assertTrue(np.array_equal(bits[6:], np.broadcast_to(bits[6], bits[6:].shape)))
            self.assertTrue((bits == 3).any())
            for t in range(P.LENGTH):
                rgb, mv, z = P._planes(tile, bits, centers, t, True)
                wall = bits[t] == 0
                np.testing.assert_array_equal(z, np.where(wall, .875, np.where(bits[t] == 2, .5, .1875)))
                np.testing.assert_array_equal(np.any(rgb[:, :, :3] != tile, axis=2), ~wall)
                self.assertFalse(mv[wall].any())
                if not t or t > 6:
                    self.assertFalse(mv.any())
                for k in (1, 2):
                    y, x = np.nonzero(z == (.1875 if k == 1 else .5))
                    vx, vy = mv[y, x].astype(int).T
                    old = bits[max(0, t-1), y+vy, x+vx]
                    self.assertTrue(((old & k) != 0).all())
                    if t:
                        visible = np.ones(len(y), bool) if k == 1 else old == 2
                        a, b = y[visible], x[visible]
                        np.testing.assert_array_equal(rgb[a, b], prev[a+vy[visible], b+vx[visible]])
                prev = rgb

    def test_disjoint_and_overlapping_selectors(self):
        for case in P.CASES:
            s, e = P.parts(case)
            xyz = P.coordinates(case)
            np.testing.assert_array_equal(xyz, P.coordinates("step/"+e))
            g = P.groups(case)
            self.assertTrue(all(v.any() and v.dtype == bool and len(v) == len(xyz) for v in g.values()))
            for group in (("near", "far"), ("even", "odd"), P.background(s)[1]):
                self.assertTrue((np.stack([g[k] for k in group]).sum(0) == 1).all())
            self.assertFalse((g["prior_both"] & ~g["near"]).any())
            self.assertFalse((g["prior_both"] & ~g["overlap"]).any())
            self.assertEqual(int(g["reopened"].sum()), 2119 if e == "counter" else 159)
        with self.assertRaises(ValueError):
            P.coordinates("unknown/brake")

    def test_host_contract(self):
        src = P.harness()
        old = P.AFTER.read_text()
        paired = old.replace("void assess(", '#include "reversal.inc"\nvoid assess(')
        paired = paired.replace("    Measure r;", "    Measure r;\n    assessReversal(mask,name,a,b);")
        self.assertEqual(P.harness(old), src)
        self.assertEqual(P.harness(paired), src)
        self.assertIn("run(gpu,net,tap,argv[id+2],3,front,true)", src)
        self.assertIn("equalInputs(ref,scene);equalInputs(bare,wall);", src)
        self.assertIn("frames==144*count", src)
        self.assertNotIn("walk30", src)
        self.assertNotIn("lab.inc", P.harness(cpu=True))
        self.assertNotIn("Gpu gpu", P.harness(cpu=True))
        with self.assertRaises(ValueError):
            P.harness(paired.replace("worst>2", "worst>5"))

    def test_blocks(self):
        methods = ("reference", "trial")
        with tempfile.TemporaryDirectory(prefix="phaseveil-trace-") as d:
            path = Path(d)/"trace.bin"
            with path.open("wb") as f:
                for i, case in enumerate(P.CASES):
                    n = len(P.coordinates(case))
                    for m in range(2):
                        for k in range(2):
                            for age in range(6):
                                f.write(bytes((i, m*2+k, age))*n)
            for i, (case, block) in enumerate(P.blocks(path, methods)):
                self.assertEqual(case, P.CASES[i])
                self.assertEqual(block.shape, (2, 2, 6, 8485 if not i % 2 else 4537, 3))
                self.assertTrue((block[..., 0] == i).all())
                self.assertTrue((block[..., 1] == np.arange(4).reshape(2, 2, 1, 1)).all())
                self.assertTrue((block[..., 2] == np.arange(6)[:, None]).all())
            for bad in ((), ("a", "a"), "ab", ("one",)):
                with self.assertRaises(ValueError):
                    list(P.blocks(path, bad))
            with path.open("ab") as f:
                f.write(b"\0")
            with self.assertRaises(ValueError):
                list(P.blocks(path, methods))
            with path.open("wb") as f:
                f.truncate(2812751)
            with self.assertRaises(ValueError):
                list(P.blocks(path, methods))


if __name__ == "__main__":
    unittest.main()

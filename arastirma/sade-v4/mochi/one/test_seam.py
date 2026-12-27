"""Integer corner cases and rejection paths. No shader, GPU or inference."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location("seam_tests", Path(__file__).with_name("seam.py"))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class Geometry(unittest.TestCase):
    def test_boundaries(self):
        wall = np.ones((3, 65), bool)
        zero = ~wall
        m = s.masks(wall, zero, zero, "x")
        self.assertEqual(np.flatnonzero(m["boundary"][0]).tolist(), [15, 31, 47, 63])
        self.assertEqual(np.flatnonzero(m["only16"][0]).tolist(), [15, 47])
        self.assertEqual(np.flatnonzero(m["repeat32"][0]).tolist(), [31, 63])
        self.assertTrue((m["boundary"] ^ m["interior"]).all())
        self.assertTrue((m["only16"] ^ m["repeat32"] == m["boundary"]).all())

    def test_cropped_edges(self):
        src, now = s.source(1)
        _, old = s.source(0)
        all_wall = ~np.logical_or.reduce([s.source(i)[1] for i in range(8)])
        self.assertEqual(all_wall.sum(), 80080)
        for axis, count, reveal in (("x", 558, 1953), ("y", 48, 2224)):
            m = s.masks(all_wall, now, old & ~now, axis)
            self.assertEqual(m["contour"].sum(), count)
            self.assertEqual(m["reveal"].sum(), reveal)
            self.assertFalse(s.edge(src, axis)[m["flat"]].any())
            self.assertTrue((s.edge(src, axis)[m["contour"]] != 0).all())
            self.assertFalse((m["boundary"] & (m["contour"] | m["reveal"])).any())

    def test_lost_and_reversed(self):
        src = np.array([[[1, 1], [0, 0], [510, -510], [2, 1]]], dtype=np.int32)
        other = np.array([[[0, 0], [1, 1], [-510, 510], [1, 0]]], dtype=np.int32)
        all_true = np.ones((1, 4), bool)
        fields = s.gradient(src, src, other)
        row = {}
        s.accumulate(row, fields, all_true, 2, "x")
        self.assertEqual([row[k] for k in ("lost", "added", "reversed", "weaker", "stronger")],
                         [1, 1, 1, 2, 1])
        self.assertEqual(row["worst_loss"], dict(x=2, y=0, frame=2, axis="x", increase=2080800))

    def test_translated_contour(self):
        ref = np.stack([s.source(i)[0] for i in range(8)]).astype(np.uint8)
        obs = ref.copy()
        obs[1, 60, 40, 1] -= 3
        rows = s.moving(ref, obs)
        self.assertEqual(sum(r["v3"] for r in rows), 0)
        self.assertEqual([(r["t"], r["compared"]) for r in rows if r["compared"] and r["signal"]=="rgb"],
                         [(1, 9), (2, 9)])

    def test_no_fake_run(self):
        expected = dict(model="small", strength=1, method="chime", frames=8, scene="stripe")
        s.identity(expected, "small", "chime")
        for changes in (dict(strength=True), dict(strength=2), dict(scene="bare"), dict(frames=4),
                        dict(model="silver"), dict(method="v3")):
            with self.assertRaises(ValueError):
                s.identity({**expected, **changes}, "small", "chime")
        with self.assertRaisesRegex(ValueError, "Supply"):
            s.report(s.LAB, "small", Path("missing"), None)

    def test_sha_guard(self):
        with self.assertRaisesRegex(ValueError, "Unexpected SHA"):
            s.load(Path(__file__), "0"*64)


if __name__ == "__main__":
    unittest.main()

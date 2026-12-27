"""CPU-only invariants. Never opens Vulkan or runs a network."""
from pathlib import Path
import unittest
import numpy as np

import one_shader as build
import one_study as m


class TestOne(unittest.TestCase):
    def setUp(self):
        r = np.random.default_rng(405)
        self.x, self.i, self.answer = m.half(r.random((3, 4096, 3)))

    def test_first_or_equal_input(self):
        for name in m.VARIANTS:
            np.testing.assert_array_equal(m.one(name, self.x, self.x, self.answer), self.answer)

    def test_neutral_response(self):
        for name in m.VARIANTS:
            np.testing.assert_allclose(m.one(name, self.x, self.i, self.i), self.x, atol=1e-7)

    def test_no_reduction(self):
        for name in m.VARIANTS:
            e, f = self.i - self.x, self.answer - self.i
            g = 1 + m.extra_gain(name, e, f)
            self.assertTrue(np.all((g >= 1) & (g < np.sqrt(2))))
            out = m.one(name, self.x, self.i, self.answer)
            self.assertTrue(np.isfinite(out).all() and np.all((out >= 0) & (out <= 1)))
            np.testing.assert_allclose(out, np.clip(self.x + f*g, 0, 1), atol=3e-7)
            base = np.clip(self.x+f, 0, 1)
            self.assertTrue(np.all(abs(out-self.x)+3e-7 >= abs(base-self.x)))

    def test_no_spatial_choice(self):
        for name in m.VARIANTS:
            exact = m.one(name, self.x, self.i, self.answer)
            for offset in (1, 15, 16, 17):
                fields = [np.roll(a, offset, axis=0) for a in (self.x, self.i, self.answer)]
                np.testing.assert_array_equal(np.roll(exact, offset, axis=0), m.one(name, *fields))

    def test_counterexample_small_signal(self):
        scores = m.small_tone()
        for name in m.VARIANTS:
            self.assertEqual(scores["clean"][name]["absolute"], 0)
        for name in ("lilt", "swell"):
            self.assertGreater(scores["stale"][name]["absolute"], scores["stale"]["chime"]["absolute"])
            self.assertLess(scores["contract"][name]["absolute"], scores["contract"]["chime"]["absolute"])

    def test_16(self):
        rows = m.seam()
        self.assertEqual(rows["j_reduced"]["seam"], 10)
        for name in m.VARIANTS:
            self.assertEqual(rows[name]["seam"], 0)

    def test_prior(self):
        old = m.previous()
        self.assertEqual(sum(v["seam_worse"] for v in old.values()), 34445)
        for v in old.values():
            self.assertEqual(v["seam_worse"], v["edge_worse"])
            self.assertEqual((v["extra_call_frames"], v["extra_resets"]), (62, 163))

    def test_reject(self):
        with self.assertRaises(ValueError):
            build.generate("bad", "chime")
        with self.assertRaises(ValueError):
            m.one("bad", self.x, self.i, self.answer)
        with self.assertRaises(ValueError):
            m.one("chime", self.x[:, :2], self.i, self.answer)

    def test_source(self):
        p = Path("/workspace/scratch/sill39/sill/v.comp")
        if not p.exists():
            self.skipTest("Private Sill source required")
        original = p.read_text()
        for name in m.VARIANTS:
            new = build.generate(original, name)
            self.assertNotIn(build.ROUTE, new)
            body = build.BODY.replace("@GAIN@", build.GAIN[name])
            self.assertEqual(new.replace(body, build.ROUTE).replace(
                build.SAVE+" g_into = into;", build.SAVE), original)
            for term in ("pair_strength", "v4_picture", "V3", "g_new", "g_first", "g_both",
                         "g_used", "GroupID", "imageLoad", "texelFetch"):
                self.assertNotIn(term, body)


if __name__ == "__main__":
    unittest.main()

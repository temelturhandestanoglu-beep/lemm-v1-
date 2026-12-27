"""Synthetic, finite scalar decisions only. No shader or network invocation."""
import unittest

import numpy as np

import keel38 as k


class Axial(unittest.TestCase):
    def setUp(self):
        self.x = np.array([.21, .4, .62])
        self.into = np.array([.75, .53, .25])
        self.zero = np.zeros(3)

    def picks(self, slot, f, candidates):
        return [k.pick(name, slot, self.x, self.into, f, candidates) for name in k.NAMES[1:]]

    def test_same_support_different_rank(self):
        # The last candidate has a larger total bias, but a smaller maximum.
        axes = [(self.into, np.array(bias)/255.) for bias in
                ((0., -.7, 0.), (.4, 0., 0.), (0., 0., -.6), (.3, -.3, .3))]
        for slot in (0, 1):
            self.assertEqual(self.picks(slot, self.zero, axes), [0, 1, 3])
            self.assertEqual(self.picks(slot, self.zero, axes[::-1]), [0, 0, 0])
            self.assertEqual(self.picks(slot, self.zero, axes[:1]), [0, None, None])
            self.assertEqual(self.picks(slot, self.zero, []), [None]*3)

    def test_half_code_and_ties(self):
        for sign in (-1, 1):
            for c in range(3):
                f = self.zero.copy()
                f[c] = sign*.5/255.
                for slot in (0, 1):
                    self.assertEqual(self.picks(slot, f, [(self.x, self.zero)]), [0]*3)
                    high = np.nextafter(f, 2*f)
                    self.assertEqual(self.picks(slot, high, [(self.x, self.zero)]), [0, None, None])
                    ties = [(self.into, f*.5), (self.into, -f*.5)]
                    self.assertEqual(self.picks(slot, self.zero, ties), [0]*3)

    def test_select_in_actual_slot(self):
        post = np.array([.16, .46, .6])
        d = k.scale(post)*.4
        predicted = .4*k.scale(self.into)
        self.assertEqual(self.picks(0, d, [(post, d)]), [0]*3)
        self.assertEqual(self.picks(1, d, [(post, d)]), [0, None, None])
        self.assertEqual(self.picks(0, predicted, [(post, d)]), [0, None, None])
        self.assertEqual(self.picks(1, predicted, [(post, d)]), [0]*3)
        for slot in (-1, 2):
            with self.assertRaises(ValueError):
                self.picks(slot, d, [])

    def test_invalid_slope(self):
        with np.errstate(all="raise"):
            axes = [(self.x, k.scale(self.x)*1.01), (self.zero, self.zero),
                    (self.zero+1, self.zero), (self.x, self.zero)]
            self.assertEqual(self.picks(1, self.zero, axes), [3]*3)
            self.assertEqual(self.picks(0, self.zero, axes), [1]*3)
            self.assertEqual(self.picks(1, k.scale(self.into), [(self.x, k.scale(self.x))]), [0]*3)
            with self.assertRaises(ValueError):
                self.picks(0, self.zero, axes+[axes[0]])

    def test_gate_and_order(self):
        rng = np.random.default_rng(38001)
        for slot in (0, 1):
            for _ in range(64):
                j = rng.uniform(.1, .9, (4, 3))
                f = rng.uniform(-.02, .02, 3)
                errors = rng.uniform(-.65, .65, (4, 3))/255.
                d = f-errors if slot == 0 else (f-errors)*k.scale(j)/k.scale(self.into)
                costs = np.max(np.abs(errors), axis=1)
                ids = np.flatnonzero(costs <= .5/255.)
                want = [0, int(ids[0]), int(np.argmin(costs))] if len(ids) else [0, None, None]
                self.assertEqual(self.picks(slot, f, list(zip(j, d))), want)

    def test_single_shader(self):
        src = "\n".join((k.s.FLAG, k.s.CREST, k.s.DECL, k.s.FIRST, k.s.SECOND,
                         k.b.m.OBS, k.AXES, k.b.QUIET, k.b.GAIN))
        base, first, best = [k.change(src, n) for n in k.NAMES[1:]]
        self.assertEqual(base, k.s.change(src, "spar"))
        self.assertEqual(first, k.b.change(base, "fender"))
        self.assertIn(k.b.GAIN, base)
        self.assertIn(k.b.GAIN, first)
        self.assertNotIn("bias37", base)
        self.assertNotIn(k.b.GAIN, best)
        self.assertIn(k.BEST, best)
        self.assertNotIn("break;", best)
        self.assertEqual(best.count("best38=1."), 1)
        for code in (base, first, best):
            self.assertEqual(code.count(k.s.GUARD), 1)
            self.assertEqual(code.count(k.b.m.OBS), 1)
            self.assertNotIn(k.b.VALID, code)
            self.assertIn("dT=mix(dT,obsT,mask36);", code)
            for op in ("V3", "imageLoad(", "imageStore(", "texture(", "texelFetch(", "barrier("):
                self.assertNotIn(op, code)
        with self.assertRaises(ValueError):
            k.change(src, "unknown")


if __name__ == "__main__":
    unittest.main()

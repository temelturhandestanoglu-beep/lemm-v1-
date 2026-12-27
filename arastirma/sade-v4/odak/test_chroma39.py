"""Offline proofs and synthetic inputs only."""
import itertools
import unittest

import numpy as np

import chroma39 as c


class Limits(unittest.TestCase):
    def test_cells(self):
        y = np.arange(0x3c01, dtype=np.uint16).view(np.float16).astype(float)*255.
        for a in (y, (y[1:]+y[:-1])*.5, .25*y[1:]+.75*y[:-1], .75*y[1:]+.25*y[:-1]):
            k = c.store(a, True)
            good = (c.LOW[k] <= a) & (a < c.HIGH[k])
            np.testing.assert_array_equal(c.store(a[good], False), k[good])
        np.testing.assert_array_equal(c.store(c.LOW, True), np.arange(256))

    def test_non_decrease(self):
        rng = np.random.default_rng(3901)
        x = rng.uniform(0, 255, (800, 3))
        q = rng.uniform(10, 240, (800, 3))
        y = q+rng.uniform(-4, 4, q.shape)
        z, eligible = c.choose(x, q, y)
        self.assertTrue((z != y).any())
        np.testing.assert_allclose(c.opp(y), c.opp(z), atol=2e-13)
        self.assertLessEqual(abs(z-y).max(), .5)
        for rt in (False, True):
            xx, qq, old, new = (c.store(a, rt) for a in (x, q, y, z))
            np.testing.assert_array_equal(c.opp(new[eligible]), np.floor(c.opp(y[eligible])+.5))
            for ref in (xx, qq):
                self.assertTrue((c.norm(new-ref) >= c.norm(old-ref)).all())
            self.assertTrue((c.chroma(new) >= c.chroma(old)).all())
        np.testing.assert_array_equal(c.choose(x, x, x)[0], x)

    def test_response_slopes(self):
        u = np.linspace(-64, 64, 2500)
        a, b = np.meshgrid(u[::7], u[::11])
        v = c.response(a, b)
        f, g = c.coefficients()
        for z, bounds in ((c.response(a+1, b)-v, (1+f.min()-2*g.max(), 1+f.max()-2*g.min())),
                          (c.response(a, b+1)-v, (1-g.max(), 1-g.min())),
                          (c.response(a+1, b-1)-v, (f.min()-g.max(), f.max()-g.min()))):
            self.assertGreaterEqual(z.min(), bounds[0]-1e-12)
            self.assertLessEqual(z.max(), bounds[1]+1e-12)

    def test_inverse(self):
        a, b = np.array([-12., 3., 13.]), np.array([-2., 7., -16.])
        theta = c.opp(c.response(a, b))
        for slot, known, other in ((0, a, b), (1, b, a)):
            (left, right), chosen = c.invert(slot, known, other-2, other+2, theta)
            self.assertTrue(left <= c.response(a, b)[1] <= right)
            z = c.response(known, chosen) if slot == 0 else c.response(chosen, known)
            np.testing.assert_allclose(c.opp(z), theta, atol=1e-10)
            self.assertIsNone(c.invert(slot, known, other-2, other+2, theta+20))
        with self.assertRaises(ValueError):
            c.invert(2, a, b, b, theta)

    def test_exact_energy_bound(self):
        rng = np.random.default_rng(3902)
        d, e = rng.integers(-10, 11, (2, 256, 3))
        for radius in (0, 1, 4):
            worst = np.max([c.norm(e-v)-c.norm(d-v) for v in itertools.product((-radius, radius), repeat=3)], axis=0)
            np.testing.assert_array_equal(c.robust(d, e, radius), worst)
        self.assertTrue(c.pair_limit(np.array([1,-1,0]), np.array([1,0,1])))
        self.assertFalse(c.pair_limit(np.array([1,-1,0]), np.array([1,0,1]), 1))

    def test_fixed_trace(self):
        c.check(c.sha256((c.D/"evidence/brakeprobe33.json").read_bytes()).hexdigest()
                == c.PINS["evidence/brakeprobe33.json"], "archive")
        records = c.json.loads((c.D/"evidence/brakeprobe33.json").read_bytes())["records"]
        y = np.asarray([[f["event"]["pinion"]["output"] for f in r["frames"][1:]] for r in records])*255.
        ref = np.asarray([r["counts"]["V3"]["event"][:4] for r in records])
        stable = (np.diff(c.opp(ref), axis=1) == 0).all(-1)
        worst = abs(np.diff(c.opp(y), axis=1)).max(-1)
        self.assertEqual(int(stable.sum()), 9)
        self.assertEqual(int((stable & (worst > 1+4*(.5+255/2048))).sum()), 6)


if __name__ == "__main__":
    unittest.main()

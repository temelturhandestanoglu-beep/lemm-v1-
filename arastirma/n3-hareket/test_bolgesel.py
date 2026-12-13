"""Offline motion tests. Pass a path to the compiled camera library."""
import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bolgesel as b  # noqa: E402
import bolgesel_olcum as r  # noqa: E402
import kenar_kontrol  # noqa: E402


LIB = Path(__file__).with_name("fit.dll" if sys.platform == "win32" else "fit.so")


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.lib = b.CameraFit(LIB)
        self.xy = b.grid(272, 480)

    def test_rotation_with_outliers(self):
        angle = np.deg2rad(-5.)
        c, s = np.cos(angle), np.sin(angle)
        ref = np.array([c, 0, s, 0, 1, 0, -s, 0, c, 350.])
        expected = b.project(ref, self.xy)
        points = self.lib.sample(expected)
        self.assertEqual(points.shape, (576, 4))
        points[::7, 2:] = (50, -17)
        points[1::31, 3] = np.nan
        model = self.lib.solve(points, 480, 395.)
        self.assertIsNotNone(model)
        self.assertGreater(model[10], .75)
        self.assertLess(model[10], .90)
        self.assertLess(np.max(np.abs(b.project(model, self.xy)-expected)), .1)

    def test_reject_bad_input_and_poor_coverage(self):
        p = self.lib.sample(np.zeros((272, 480, 2), 'f'))
        self.assertIsNone(self.lib.solve(p[:31], 480, 350.))
        self.assertIsNone(self.lib.solve(p, 480, np.inf))
        self.assertIsNone(self.lib.solve(p[p[:, 0] < 0], 480, 350.))
        self.assertIsNone(self.lib.solve(p*np.nan, 480, 350.))
        self.assertAlmostEqual(self.lib.solve(p, 480, 350.)[10], 1.)


class SelectorTests(unittest.TestCase):
    def setUp(self):
        self.xy = b.grid(20, 24)
        self.a = np.random.default_rng(3).integers(0, 240, self.xy[0].shape).astype('f')
        self.zero = np.zeros((*self.a.shape, 2), 'f')
        self.f5 = self.zero.copy()
        self.f5[..., 0] = 3
        self.old = np.zeros_like(self.a, bool)

    def choices(self, cur, f5, camera, support=.9):
        return b.decide(self.a, cur, self.xy, f5, camera, support, self.old)

    def test_tie_fallback_and_stationary(self):
        self.old[:] = True
        for cam, ratio in ((self.f5, 1.), (None, 1.), (self.zero, .54), (self.zero, np.nan)):
            self.assertFalse(any(q.any() for q in self.choices(self.a, self.f5, cam, ratio)[1:]))
        self.assertFalse(any(q.any() for q in self.choices(self.a, self.zero, self.f5)))
        self.assertTrue(self.choices(self.a, self.f5, self.zero)[2][8, 8])

    def test_invalid_f5_is_separate_from_normal_vote(self):
        self.f5[..., 0] = 100
        point, single, hybrid, rescue = self.choices(self.a, self.f5, self.zero)
        self.assertFalse((point | single | hybrid).any())
        self.assertTrue(rescue.all())
        self.assertFalse(self.choices(self.a, self.f5, self.f5)[3].any())
        self.assertFalse(self.choices(255-self.a, self.f5, self.zero)[3].any())
        self.a.fill(10)
        self.assertFalse(self.choices(self.a, self.f5, self.zero)[3].any())

    def test_hysteresis_tracks_match_and_clears_on_failure(self):
        self.a[:] = (self.xy[0] % 2)*16 + self.xy[1]
        self.old[9, 9] = True
        camera = self.zero.copy()
        camera[..., 0] = 2
        f5 = camera.copy()
        f5[..., 1] = 1
        _, single, hybrid, _ = self.choices(self.a, f5, camera)
        self.assertFalse(single.any())
        self.assertEqual(np.argwhere(hybrid).tolist(), [[9, 7]])
        self.assertFalse(self.choices(self.a, f5, camera, 0.)[2].any())


class ControlTests(unittest.TestCase):
    def test_controls_change_outside_only(self):
        fields = np.zeros((2, 25, 25, 2), '<f2')
        fields[1, ..., 0] = 1
        fields[1, :, -1] = 0
        fields[1, 12, 12, 0] = 70
        out, _, masks = next(kenar_kontrol.controls(fields))
        self.assertEqual([out[k][12, 12, 0] for k in ('F5', 'zero', 'clamp', 'local')], [70, 0, 12, 1])
        for method, mask in masks.items():
            self.assertEqual(int(mask.sum()), 1)
            np.testing.assert_array_equal(out[method][~mask], fields[1][~mask])


class ScoreTests(unittest.TestCase):
    def test_counts_and_f5_identity(self):
        ims = np.zeros((3, 2, 2), 'u1')
        f5 = np.zeros((*ims.shape, 2), '<f2')
        f5[2, 1, 1] = (8, 0)
        truth = [(np.zeros((2, 2, 2)), np.ones((2, 2), bool), ims[0])]*2
        stream = [({'F5': flow, 'correct': np.zeros_like(flow)}, {}, {}) for flow in f5[1:]]
        result = r.score('walk', ims, f5, truth, [None, None], stream)['summary']
        row = result['correct']['all']
        self.assertEqual((row['n'], row['tracked'], row['removed4'], row['removed']), (8, 4, 1, 1))
        stream[1][0]['F5'] = np.zeros_like(f5[1])
        with self.assertRaisesRegex(ValueError, 'Modified F5'):
            r.score('walk', ims, f5, truth, [None, None], stream)

    def test_mask_changes_and_invisible_area(self):
        ims = np.zeros((3, 2, 3), 'u1')
        f5 = np.zeros((*ims.shape, 2), '<f2')
        f5[1, 0, 0, 0] = -5
        vis = np.ones((2, 3), bool)
        vis[0, 2] = False
        truth = [(np.zeros((2, 3, 2)), vis, ims[0])]*2
        a, z = np.ones_like(vis), np.zeros_like(vis)
        stream = [({'F5': field}, {}, {'vote': v}) for field, v in zip(f5[1:], (a, z))]
        result = r.score('walk', ims, f5, truth, [None, None], stream)
        self.assertEqual(result['summary']['F5']['outside']['n'], 1)
        self.assertEqual(result['votes']['vote'], dict(chosen=5, unscored=1, switches=5))


if __name__ == '__main__':
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        LIB = sys.argv.pop(1)
    unittest.main()

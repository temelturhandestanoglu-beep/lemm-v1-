"""Small CPU regressions for the research prototype. No game or WARP required."""
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import n3_prototip as n  # noqa: E402


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.config = patch.multiple(n, W=256, H=208, DERINLIKSIZ=True)
        self.config.start()
        self.addCleanup(self.config.stop)
        self.rng = np.random.default_rng(13)
        self.depth = np.full((n.H, n.W), .5)

    def test_search_both_signs_and_padding(self):
        prev = self.rng.random((n.H, n.W), dtype=np.float32)
        for dx in (-160, -80, 80, 160):
            with self.subTest(dx=dx):
                cur = np.roll(prev, -dx, axis=1)
                guess = np.zeros((n.H//8, n.W//8, 2))
                guess[..., 0] = dx
                mv, sad, _ = n.blok_ara(cur, prev, 8, guess, 2)
                col = 0 if dx > 0 else -1
                self.assertTrue((mv[:, col, 0] == dx).all())
                self.assertTrue((sad[:, col] == 0).all())
                np.testing.assert_array_equal(n.sad_at(cur, prev, mv), sad)

    def test_stop_then_reverse(self):
        prev = self.rng.random((n.H, n.W), dtype=np.float32)
        # 80px is beyond the old limit and a cold coarse search from zero.
        cur = np.roll(prev, 80, axis=1)
        history = np.array([0., 0., 0., 0., 0., 0., math.log(180), 0.])
        with patch.object(n, 'kamera_kestir', return_value=(None, 0.)):
            _, out, mask, fit, _ = n.kare_akisi(cur, prev, self.depth, history, self.rng, 180, sabit=True)
        self.assertIsNone(fit)
        self.assertFalse(mask.any())
        self.assertGreater((abs(out[:, 96:-16, 0]+80) < .5).mean(), .99)

    def test_candidate_cost_competes_with_best_so_far(self):
        # On adjacent blocks the local, previous and global guesses win respectively.
        with patch.multiple(n, H=8, W=24):
            img = np.zeros((8, 24))
            samples = [(np.full((1, 3, 2), k), np.zeros((1, 3)), np.array([cost]))
                       for k, cost in enumerate(([1, 9, 9], [2, 1, 4], [3, 3, 1]))]
            with (patch.object(n, 'blok_akis_ince', side_effect=samples),
                  patch.object(n, 'kuresel_kayma', return_value=None),
                  patch.object(n, 'kamera_kestir', return_value=(None, 0.))):
                _, out, _, _, _ = n.kare_akisi(img, img, img, np.zeros(8), self.rng, 18.)
            np.testing.assert_array_equal(out[0, ::8, 0], [0, 1, 2])

    def test_fixed_focal_length_is_not_fitted(self):
        u, v = self.rng.uniform(0, 200, (2, 24))
        d = np.full_like(u, .5)
        f = n.odak_piksel(n.W, 70)
        th = np.array([0., 0., 0., 0., 0., 0., math.log(f), 0.])
        other = th.copy()
        other[1], other[6] = .05, math.log(f * .8)
        obs = n.kamera_akisi(other, u, v, d)
        with patch.object(n, 'kamera_akisi', wraps=n.kamera_akisi) as projection:
            fit = n.gn(th, u, v, d, obs, sabit=True)
        self.assertEqual(fit[6], th[6])
        self.assertTrue(all(call.args[0][6] == th[6] for call in projection.call_args_list))
        np.testing.assert_array_equal(fit[3:6], [0, 0, 0])
        self.assertGreater(fit[1], .01)

    def test_invalid_fov_and_divergent_fit(self):
        for deg in (0, 180, -2, np.nan, np.inf):
            with self.assertRaises(ValueError):
                n.odak_piksel(n.W, deg)
        x = np.arange(12.)
        th = np.zeros(8)
        for invalid in (900, -900, np.nan):
            th[6] = invalid
            self.assertIsNone(n.gn(th, x, x, x, np.zeros((12, 2))))
        with patch.object(n, 'gn', return_value=None):
            fit, support = n.kamera_kestir(np.zeros((8, 8, 2)), np.ones((8, 8)),
                                            self.depth[:8, :8], self.rng, 180)
            self.assertIsNone(fit)
            self.assertEqual(support, 0)

    def test_flat_input_without_history(self):
        image = np.ones(self.depth.shape, dtype='f')
        _, out, mask, fit, _ = n.kare_akisi(image, image, self.depth, None, self.rng, 180)
        self.assertIsNone(fit)
        self.assertFalse(mask.any())
        self.assertTrue(np.isfinite(out).all())


if __name__ == '__main__':
    unittest.main()

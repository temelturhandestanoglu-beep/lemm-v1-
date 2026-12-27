"""Küçük elle kurulmuş örnekler. Aygıt açılmaz."""
import unittest
import numpy as np

import gate42 as g


class Probe(unittest.TestCase):
    def setUp(self):
        self.a, _ = g.bank('still', 1)
        self.a[:, 0] = [2., 1., -3., 1.]
        self.a[:, 2] = [6., -3., -1., 1.]
        self.a[:, 4] = [-2., 2., 5., 1.]

    def expect(self, policy, expected_c, expected_y):
        out, c = g.evaluate(self.a, policy)
        np.testing.assert_allclose(c, expected_c)
        np.testing.assert_allclose(out, np.tile(expected_y, (len(out), 1)))

    def test_all_keep_full_fresh(self):
        for p in g.POLICIES:
            self.expect(p, 1., [8., -2., -4.])
        self.a[:, 6, 2] = 0.
        self.a[:, 2] = np.nan
        for p in g.POLICIES:
            self.expect(p, 0., [4., 2., -6.])

    def test_composed_age_and_missed_second_hop(self):
        self.a[:, 6, 3] = 2.
        self.expect('base', 1., [8., -2., -4.])
        self.expect('joint', 1., [0., 3., 2.])
        self.a[:, 4, 3] = 0.
        self.expect('chain', 0., [4., 2., -6.])
        self.a[:, 6, 3] = 3.
        self.expect('base', 0., [4., 2., -6.])

    def test_reversal_and_common_acceleration(self):
        self.a[:, 7, :2] *= -1.
        self.expect('motion', 0., [4., 2., -6.])
        self.a[:, 7, 2:] = [6., -2.]
        self.expect('motion', 1., [8., -2., -4.])
        self.a[:, 8, :2] = 0.
        self.expect('motion', 1., [8., -2., -4.])
        self.a[:, 8, 2:] = 0.
        self.expect('motion', 0., [4., 2., -6.])

    def test_light_and_depth(self):
        self.a[:, 3, :3] -= 6.
        self.expect('surface', .5, [6., 0., -5.])
        self.a[:, 10, 0] = 6.
        self.expect('surface', 1., [8., -2., -4.])
        self.a[:, 3, 3] *= 1.1
        self.expect('surface', 0., [4., 2., -6.])

    def test_scalar_only_for_innovation(self):
        self.a[:, 10, 2] = 1.
        self.a[:, 11] = [1., 0., 0., 1.]
        self.expect('edge', .5, [6., 0., -5.])
        self.a[:, 11, 3] = 0.
        self.expect('edge', 1., [8., -2., -4.])

    def test_float16_before_even_rounding(self):
        np.testing.assert_array_equal(g.rgb8(np.array([-2, 0, 127.5, 255, 256.])), [0, 0, 128, 255, 255])

    def test_slot_and_control(self):
        for case in g.CASES:
            a, target = g.bank(case, 10)
            np.testing.assert_array_equal(a[:10, 0, :3]+a[10:, 0, :3], target[:10])
            np.testing.assert_array_equal(target[:10], target[10:])
            for p in g.POLICIES:
                y, c = g.evaluate(a, p)
                self.assertTrue(np.isfinite(y).all() and ((0. <= c) & (c <= 1.)).all())

    def test_losses_and_ambiguity_preserved(self):
        for case in ('thin', 'flicker', 'alias'):
            a, target = g.bank(case, 8)
            r, _ = g.measure(a, target, 'joint')
            b, _ = g.measure(a, target, 'base')
            if case == 'alias':
                self.assertEqual(b, r)
            else:
                self.assertGreater(r['raw_rms'], b['raw_rms'])


if __name__ == '__main__':
    unittest.main()

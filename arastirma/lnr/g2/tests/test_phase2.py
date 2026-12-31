import unittest

import numpy as np
import phase2


class Phase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = phase2.sweep(phase2.a1)

    def test_old_peaks_and_signs(self):
        r = self.result["old"]
        np.testing.assert_allclose([a["bright_peak"] for a in r],
                                   [0,.0061122,.0083466,.0061122,0], atol=1e-6)
        np.testing.assert_allclose([a["dark_peak"] for a in r],
                                   [.0037593,0,0,0,.0037593], atol=1e-6)
        self.assertEqual([a["dark_width"] for a in r], [2,0,0,0,2])
        self.assertEqual([a["bright_width"] for a in r], [0,3,3,3,0])
        self.assertEqual(self.result["period_max"],0.)
        self.assertGreater(self.result["phase_max"],.001)

    def test_first_difference(self):
        rows = phase2.a1_trace()
        self.assertEqual(rows[2]["raw"], 0.)
        self.assertEqual(rows[2]["detail"], 0.)
        self.assertGreater(rows[2]["context"], .3)
        self.assertGreater(rows[2]["Y"], .001)
        self.assertEqual(rows[4]["Y"],0.)

    def test_identity(self):
        r = phase2.sweep(lambda x:x)
        self.assertEqual(r["phase_max"],0.)
        self.assertEqual(r["bright_peak"],0.)
        self.assertEqual(r["dark_peak"],0.)
        self.assertTrue(all(a["model_flicker"] == 0. for a in r["subpixel"]))
        self.assertTrue(all(a["input_change"] > 0 for a in r["subpixel"]))
        self.assertTrue(all(a["switches"] == 0 for a in r["subpixel"]))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            phase2.sweep(lambda x:x*float("nan"))

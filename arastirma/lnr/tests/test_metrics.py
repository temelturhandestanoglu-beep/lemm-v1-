"""Dondurulmuş ölçüm kontrolleri; ağ veya ürün dosyası gerektirmez."""

import unittest
import numpy as np
from tools.metrics import controls, edge, edge_score, score


class Metrics(unittest.TestCase):
    def test_controls(self):
        c = controls()
        self.assertEqual(c["false_alarms"], 0)
        self.assertEqual(c["clean_max"], 0)
        self.assertAlmostEqual(c["positive"], 0.04, places=6)
        self.assertAlmostEqual(c["negative"], 0.03, places=6)
        self.assertAlmostEqual(c["bright"], 0.05, places=6)
        self.assertAlmostEqual(c["dark"], 0.06, places=6)
        self.assertAlmostEqual(c["flicker"], 0.02, places=6)
        self.assertAlmostEqual(c["gain"], 0.5, places=5)
        self.assertAlmostEqual(c["energy"], 0.25, places=5)
        self.assertGreater(c["chroma"], 0.01)
        self.assertGreater(c["blur"], 1)

    def test_empty_masks_no_score(self):
        d = edge()
        a = score(d, d["t"], d["bt"])
        for k in [
            "ghost1",
            "reverse2",
            "skin",
            "t_moving_mae",
            "r_static_mae",
            "t_static_gain",
            "recovery",
            "hud_mae",
        ]:
            self.assertIsNone(a[k])
        self.assertEqual(a["ghost1_n"], 0)
        self.assertEqual(a["t_static_protect"], 0.0)
        self.assertIsNone(edge_score(d, d["t"] * 0)["width10_90"])

    def test_real_lighting_not_a_trail(self):
        d = edge()
        d["age"][1] = 1
        d["old"][1] = 1.0
        d["t"][1] += 0.04
        self.assertIsNone(score(d, d["t"], d["bt"])["ghost1"])
        d["bt"][1] += 0.04
        a = score(d, d["t"], d["bt"])
        self.assertEqual(a["ghost1"], 0.0)
        self.assertEqual(a["reverse1"], 0.0)
        self.assertEqual(a["flicker"], 0.0)
        self.assertGreater(a["static_change"], 0.0)

    def test_hdr_nan_and_broadcast_rejected(self):
        d = edge()
        for y in [d["x"][:1], d["t"] * np.nan, d["t"] * 2]:
            with self.assertRaises(ValueError):
                score(d, y, d["bt"])

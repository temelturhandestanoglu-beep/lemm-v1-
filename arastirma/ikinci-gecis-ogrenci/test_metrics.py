import json
import math
import unittest

import numpy as np

from metrics import excess, quality


def clip(values):
    return np.array(values, dtype=np.float32) / np.float32(255)


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.ref = np.zeros((2, 2, 3, 3), dtype=np.float32)
        self.mask = np.zeros(self.ref.shape[:-1], dtype=bool)
        self.mask[:, 0, 0] = True

    def test_identical_and_single_frame(self):
        out = quality(self.ref, self.ref, self.mask)
        self.assertTrue(all(type(v) is float and v == 0 for v in out.values()))
        json.dumps(out, allow_nan=False)
        still = self.ref[:1, :1, :1]
        out = quality(still, still)
        self.assertIsNone(out["temporal_mae"])
        self.assertNotIn("revealed_mae", out)
        self.assertEqual(out["grad_mae"], 0)

    def test_signed_and_unsigned_errors(self):
        a = clip([[[[5, 2, 8], [1, 4, 8]]]])
        b = clip([[[[2, 4, 8], [4, 2, 8]]]])
        out = quality(a, b)
        self.assertAlmostEqual(out["mae"], 5 / 3)
        self.assertAlmostEqual(out["rmse"], math.sqrt(26 / 6))
        self.assertEqual([out["mae_" + c] for c in "rgb"], [3, 2, 0])
        self.assertEqual([out["bias_" + c] for c in "rgb"], [0, 0, 0])
        self.assertAlmostEqual(out["grad_mae"], 10 / 3)
        self.assertEqual(out["p95"], 3)
        self.assertEqual(out["p99"], 3)
        self.assertEqual(quality(b, a)["mae"], out["mae"])

    def test_spatial_temporal_mask(self):
        # One corner in the second frame changes on every channel. Across both
        # frames there are 14 adjacent pairs per channel, and two have error 12.
        a = self.ref.copy()
        a[1, 0, 0] = 12 / 255
        out = quality(a, self.ref, self.mask)
        self.assertEqual(out["revealed_mae"], 6)
        self.assertEqual(out["temporal_mae"], 2)
        self.assertAlmostEqual(out["grad_mae"], 24 / 14)
        self.assertEqual(out["bias_b"], 1)
        self.assertEqual(quality(self.ref, a)["bias_b"], -1)

    def test_shared_history_cancels(self):
        a = self.ref.copy()
        a[:, 0, 0] = 1
        out = excess(a, self.ref, a, self.ref, self.mask)
        self.assertEqual(out, {"excess_mae": 0, "excess_fraction_gt2": 0})

    def test_sign_threshold_and_pixel_denominator(self):
        a = clip([[[[128, 0, 0], [0, 0, 2], [255, 255, 255]]]])
        b = clip([[[[126, 0, 0], [0, 0, 0], [0, 0, 0]]]])
        c = np.zeros_like(a)
        d = c.copy()
        d[0, 0, 1, 2] = 2 / 255
        selection = np.array([[[True, True, False]]])
        # Errors 2 and 4 on selected pixels, a single offending blue channel.
        out = excess(a, b, c, d, selection)
        self.assertEqual(out["excess_mae"], 1)
        self.assertEqual(out["excess_fraction_gt2"], 0.5)

    def test_invalid_inputs(self):
        for value in [np.nan, np.inf, -np.inf, -0.01, 1.001]:
            bad = self.ref.copy()
            bad[-1, -1, -1, -1] = value
            with self.assertRaises(ValueError):
                quality(self.ref, bad)
            with self.assertRaises(ValueError):
                excess(self.ref, self.ref, bad, self.ref, self.mask)
        for bad in [self.ref[:1], self.ref[..., 0], self.ref[:0], self.ref.astype(int)]:
            with self.assertRaises(ValueError):
                quality(bad, self.ref)
        for bad in [self.mask[:1], self.mask.astype(int), self.mask & False]:
            with self.assertRaises(ValueError):
                quality(self.ref, self.ref, bad)
            with self.assertRaises(ValueError):
                excess(self.ref, self.ref, self.ref, self.ref, bad)


if __name__ == "__main__":
    unittest.main()

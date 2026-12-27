"""Synthetic integer diagnostics. No model or Vulkan calls."""
import importlib.util
from pathlib import Path
import unittest
import unittest.mock

import numpy as np

spec = importlib.util.spec_from_file_location("test_phase_module", Path(__file__).with_name("phase.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class Phase(unittest.TestCase):
    def test_never_covered(self):
        occupied = np.zeros((320, 320), bool)
        for t in range(8):
            bare = p.source(t, True)
            occupied |= (p.source(t, False) != bare).any(-1)
        np.testing.assert_array_equal(~occupied, p.wall())
        self.assertEqual(int(p.wall().sum()), 80080)

    def test_signs_and_quantization(self):
        a = np.array([[0, 255, 0], [255, 0, 255], [254, 1, 254]], np.uint8)
        self.assertEqual(p.deltas(a).tolist(), [[510, 510], [-2, -2]])
        self.assertEqual(p.rate(0, 0)["percent"], None)

    def test_bins_and_16_not_32(self):
        x = np.array([0, 15, 16, 24, 31, 32, 150])
        t = np.full_like(x, 1)
        y = np.full_like(x, 104)
        table = p.bins(t, y, x)
        self.assertEqual(table["texture_seam"][0].tolist(), [2, 1, 1, 0, 2, 2, 0])
        self.assertEqual(table["block_depth"][0].tolist(), [0, 0, 0, 7, 0, 0, 6])
        self.assertEqual(table["stripe_step"][0][4], 0)
        self.assertEqual(table["stripe_sweep"][0][-1], 3)
        self.assertEqual(table["stripe_step"][0][-1], 4)

    def test_pairs_and_reset_exclusion(self):
        fields = np.ones((7, 2), bool)
        hits = np.array([[1,1], [1,0], [0,1], [1,1], [1,0], [0,0], [0,0]], bool)
        fields[1, 1] = False
        self.assertEqual(p.pairwise(fields, hits),
                         dict(n=5, even_only=2, odd_only=0, both=1, neither=2))

    def test_indexed_control(self):
        pair = np.full((8, 3, 3, 3), 40, np.uint8)
        a = pair.copy()
        a[2:, 0, 0, 0] += 2
        a[2:, 0, 1, 0] += 3
        b = pair.copy()
        b[2:, 0, 1, 0] += 3
        b[2:, 0, 2, 0] += 2
        rows = {("v3", "stripe"):pair, ("v3", "bare"):pair,
                ("spar", "stripe"):a, ("spar", "bare"):b}
        mask = np.zeros((7, 3, 3), bool)
        mask[1, 0] = True
        ix = np.nonzero(mask)
        with unittest.mock.patch.object(p, "wall", return_value=np.ones((3, 3), bool)):
            d = p.control(rows, ix, np.array([1, 1, 0], bool), p.deltas(a)[ix], ix[2], ix[1], ix[0]+1)
        for k in ("both_jump", "same_signed_jump", "event_only", "bare_only"):
            self.assertEqual(d[k], 1)

    def test_digest_rejection(self):
        with self.assertRaisesRegex(ValueError, "Prior SHA"):
            p.inputs(Path("."), "silver", Path(__file__), None, "0"*64, None)


if __name__ == "__main__":
    unittest.main()

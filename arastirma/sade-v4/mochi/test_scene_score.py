"""Yalnız yapay RGBA akışları ve sabit başvuru özetleri. Model çalıştırılmaz."""
from hashlib import sha256
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import scene_score as s


class GuardTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "v3.rgba"
        self.path.write_bytes(b"a")

    def test_method_guards(self):
        other = self.path.with_name("candidate.rgba")
        other.write_bytes(b"b")
        pairs = [("V3", self.path), ("candidate", other)]
        self.assertEqual(s.method_paths(pairs)["V3"], self.path)
        for items in ([pairs[0]], [("v3", self.path), pairs[1]],
                      [pairs[0], ("other", self.path)], [pairs[0], ("v3", other)],
                      [pairs[0], ("bad/name", other)]):
            with self.subTest(names=items), self.assertRaises(ValueError):
                s.method_paths(items)

    def test_format_and_alpha(self):
        with patch.object(s.scenes, "SHAPE", (3, 10, 2, 3)):
            with self.assertRaisesRegex(ValueError, "length"):
                s.rgba(self.path)
            blob = bytes([1, 2, 3, 255]) * 180
            self.path.write_bytes(blob)
            rgb, digest = s.rgba(self.path)
            self.assertEqual(digest, sha256(blob).hexdigest())
            self.assertEqual(rgb[0, 0, 0, 0].tolist(), [1, 2, 3])
            del rgb
            self.path.write_bytes(blob[:3] + b"\x00" + blob[4:])
            with self.assertRaisesRegex(ValueError, "alpha"):
                s.rgba(self.path)

    def test_npz_pin(self):
        self.assertEqual(s.scenes.sha(s.MANIFEST), s.PIN)
        with self.assertRaisesRegex(ValueError, "unexpected NPZ"):
            s.inputs("S1", self.path)
        with patch.object(s, "PIN", "bad"), self.assertRaisesRegex(ValueError, "record"):
            s.inputs("S0", self.path)

    def test_nonfinite(self):
        with self.assertRaisesRegex(ValueError, "invalid MV"):
            s.Warp(np.full((2, 3, 2), np.nan))

    def test_motion_fraction_and_border(self):
        field = np.array([[10, 20], [50, 60]], dtype="u1")[..., None]
        mv = np.array([[[.25, .5], [.5, 0]], [[-.25, 0], [0, 0]]], dtype="<f2")
        w = s.Warp(mv)
        self.assertEqual(w.valid.tolist(), [[True, False], [False, True]])
        self.assertEqual(w.sample(field)[0, 0, 0], 32.5)
        self.assertEqual(w.sample(field)[1, 1, 0], 60)

    def test_jumps_thresholds(self):
        row = {}
        a = np.array([[1, 0], [2, 0], [0, -2], [0, 0], [8, 8]])
        v = np.array([[0, 0], [0, 0], [0, -1], [3, -2], [0, 0]])
        s.jumps(row, "c", a, v, np.array([1, 1, 1, 1, 0], bool))
        self.assertEqual(row, dict(c_v3_stable=2, c_new=1, c_added=2, c_removed=1))

    def test_texture_direction(self):
        x = np.array([[[0, 0, 0], [2, 0, 0], [4, 0, 0]]], dtype="i4")
        y = np.array([[[3, 0, 0], [3, 0, 0], [2, 0, 0]]], dtype="i4")
        row = {}
        s.texture(row, x, y, x)
        self.assertEqual(row["edges"], 2)
        self.assertEqual(row["source_gradient_sq"], 8)
        self.assertEqual(row["output_gradient_sq"], 1)
        self.assertEqual(row["added_lost"], 1)
        self.assertEqual(row["added_reversed"], 1)


@unittest.skipUnless(importlib.util.find_spec("cv2"), "Sahne sanal ortamındaki OpenCV gerekir")
class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import cv2
        cv2.setNumThreads(1)

    def setUp(self):
        self.x = np.full((5, 6, 3), 110, dtype="u1")
        self.prior = self.x.copy()
        self.y = self.x.copy()
        self.before = self.x.copy()
        self.v = self.x.copy()
        self.mv = np.zeros((5, 6, 2), dtype="<f2")

    def frame(self):
        h = sha256()
        row, peaks = s.frame(self.x, self.prior, self.mv, self.y, self.before,
                             self.v, self.prior, 3, h)
        return row, peaks, h.hexdigest()

    def test_change_is_not_effect_motion(self):
        self.x[1:] += 15
        self.x[0] += 10
        self.y[:] = self.x
        self.v[:] = self.x
        row, _, _ = self.frame()
        self.assertEqual(row["changed"], 24)
        self.assertEqual(row["quiet"], 6)
        self.assertGreater(row["rgb_motion_tv"], 0)
        self.assertEqual(row["rgb_tv"], 0)
        self.assertEqual(row["lab_n"], 12)
        self.assertEqual(row["lab_ge23"], 0)

    def test_transport_sign(self):
        self.mv[..., 0] = 1
        self.before[1, 3, 0] -= 9
        self.y[1, 2, 0] -= 9
        row, _, _ = self.frame()
        self.assertEqual(row["valid"], 25)
        self.assertEqual(row["screen_tv"], 18)
        self.assertEqual(row["rgb_tv"], 0)
        self.assertEqual(row["colour_tv"], 0)
        self.assertEqual(row["screen_rgb_new"], 2)
        self.assertEqual(row["rgb_new"], 0)
        self.assertEqual(row["lab_n"], 9)

    def test_signed_difference_and_regret(self):
        _, _, fixed = self.frame()
        self.y[3, 2, 1] -= 9
        self.v[4, 3, 0] += 2
        row, peaks, digest = self.frame()
        self.assertEqual(fixed, digest)
        self.assertEqual(row["rgb_loss"], 81)
        self.assertEqual(row["rgb_gain"], 4)
        self.assertEqual(row["colour_sq"], 162)
        self.assertEqual(row["rgb_removed"], 1)
        self.assertEqual(row["colour_new"], 1)
        self.assertEqual(peaks["rgb_sq"], {"t": 3, "x": 2, "y": 3, "value": 81})

    def test_empty_support(self):
        self.mv[..., 1] = -100
        row, peaks, _ = self.frame()
        self.assertIsNone(s.means(row)["rgb_tv"])
        self.assertIsNone(s.means(row)["lab_fraction"])
        self.assertIsNone(peaks["rgb_sq"])
        self.assertEqual(row["outside"], 30)

    def test_lab_and_neutral(self):
        self.y += 30
        row, _, _ = self.frame()
        self.assertEqual(row["colour_sq"], 0)
        self.assertEqual(row["lab_ge23"], 12)
        self.assertGreater(row["lab_excess"], 0)

    def test_reset_and_warmup(self):
        x = np.tile(self.x, (3, 10, 1, 1, 1))
        motion = np.tile(self.mv, (3, 10, 1, 1, 1))
        y = x.copy()
        y[:, :2] = 255
        y[0, 2, 1, 2, 0] += 7
        y[0, 9, 3, 2, 0] += 11
        result = s.measure(x, motion, y, x)
        self.assertEqual(result["all"]["sums"]["rgb_tv"], 18)
        self.assertEqual(result["all"]["sums"]["valid"], 3 * 7 * 30)
        self.assertEqual(result["scenes"]["satranc"]["sums"]["rgb_tv"], 0)
        self.assertEqual(result["all"]["worst_frame"]["rgb_rms"]["t"], 9)
        self.assertEqual(result["all"]["peaks"]["rgb_sq"]["value"], 121)


if __name__ == "__main__":
    unittest.main()

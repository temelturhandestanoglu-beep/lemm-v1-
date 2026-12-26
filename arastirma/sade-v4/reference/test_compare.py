"""Numerical controls. Generated test arrays and PNGs are not game captures."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

import compare as c


class Checks(unittest.TestCase):
    def setUp(self):
        self.descriptor = dict(scene="test", frame=12, input_sha256="a"*64, history="cut0",
                               guides="test", settings="test", family="Small", width=76, height=67,
                               stage="nr", network="standard", method="v3-3", png="a.png",
                               png_sha256="b"*64)
        self.arr = np.random.default_rng(76).integers(5, 240, (67, 76, 3), dtype=np.uint8)

    def test_pairing_rejections(self):
        for k, v in dict(scene="other", frame=13, input_sha256="d"*64, history="cut1",
                         guides="missing", settings="other", family="Silver", width=75, height=68,
                         stage="display", network="ngx", method="v4-2").items():
            with self.subTest(field=k), self.assertRaises(ValueError):
                c.comparable(self.descriptor, dict(self.descriptor, **{k: v}))
        with self.assertRaises(ValueError):
            c.comparable(self.descriptor, dict(self.descriptor, network="optimized", method="v4-3"))
        for bad in [None, {"frame": True}, {"width": 0}, {"png_sha256": "0"}, {"family": "unknown"}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.validate_descriptor(dict(self.descriptor, **bad) if bad else bad)
        with self.assertRaises(ValueError):
            c.validate_descriptor({k: v for k, v in self.descriptor.items() if k != "scene"})

    def test_pairing_accept(self):
        for method in ("single", "real2", "v4-3"):
            c.comparable(self.descriptor, dict(self.descriptor, method=method))
        c.comparable(self.descriptor, dict(self.descriptor, network="optimized"))

    def test_offsets(self):
        c.registration(self.arr, self.arr.copy())
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if (dx, dy) != (0, 0):
                    with self.subTest(dx=dx, dy=dy), self.assertRaisesRegex(ValueError, "misregistration"):
                        c.registration(self.arr, np.roll(self.arr, (dy, dx), axis=(0, 1)))

    def test_blur(self):
        # Numerical 3x3 average on the synthetic fixture, evaluated on the inner area.
        a = self.arr.astype(np.int32)
        b = sum(a[i:i+65, j:j+74] for i in range(3) for j in range(3)) // 9
        out = c.metrics(self.arr[1:-1, 1:-1], b.astype(np.uint8))
        self.assertLess(out["luma_edge_ratio"], 0.4)
        self.assertGreater(out["edge_error"], 25)

    def test_constant_cast(self):
        b = self.arr + np.uint8([4, 1, 0])
        out = c.metrics(self.arr, b)
        self.assertEqual(out["bias_rgb"], [4, 1, 0])
        self.assertEqual(out["mae_rg_bg"], [3, 1])
        self.assertEqual(out["within_1_pct"], 0)
        self.assertAlmostEqual(out["luma_edge_ratio"], 1, places=5)
        self.assertAlmostEqual(out["rms"], (17/3)**0.5, places=5)

    def test_flat(self):
        a = np.zeros_like(self.arr)
        m = c.metrics(a, a)
        self.assertEqual(m["mae"], 0)
        self.assertEqual(m["within_1_pct"], 100)
        self.assertIsNone(m["psnr_db"])
        self.assertIsNone(m["luma_edge_ratio"])
        self.assertEqual(c.metrics(a, a+255)["psnr_db"], 0)

    def test_rim_tile_and_roi(self):
        b = self.arr.copy()
        b[64:, 64:] += 10
        out = c.compare(self.arr, b, {"safe": (0, 0, 64, 64), "rim": (64, 64, 12, 3)})
        self.assertEqual(out["tiles"]["max_xy"], [64, 64])
        self.assertEqual(out["tiles"]["mae_max"], 10)
        self.assertEqual(out["safe"]["mae"], 0)
        self.assertEqual(out["rim"]["mae"], 10)
        with self.assertRaisesRegex(ValueError, "ROI"):
            c.compare(self.arr, b, {"rim": (64, 64, 12, 4)})

    def test_external(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            base = Path(d)
            im = base / "a.png"
            Image.fromarray(self.arr).save(im)
            sha = hashlib.sha256(im.read_bytes()).hexdigest()
            source = dict(self.descriptor, png_sha256=sha)
            ref, alt = base / "ref.json", base / "alt.json"
            ref.write_text(json.dumps(source))
            alt.write_text(json.dumps(dict(source, method="v4-3")))
            out = c.external(ref, alt, [1, 1, 10, 10])
            self.assertEqual(out["region"]["mae"], 0)
            json.dumps(out, allow_nan=False)
            with self.assertRaisesRegex(ValueError, "format/size"):
                c.read_png(im, (67, 76), sha)
            with self.assertRaisesRegex(ValueError, "digest"):
                c.read_png(im, (76, 67), "0"*64)
            Image.fromarray(self.arr[..., 0]).save(im)
            with self.assertRaisesRegex(ValueError, "RGB8"):
                c.read_png(im, (76, 67), hashlib.sha256(im.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()

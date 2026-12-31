"""Opt in with LNR_VK_EXE. Independent RGB and feature oracle on a variable-size stream."""

import json
import os
from pathlib import Path
import struct
import subprocess
import unittest
import uuid

import numpy as np


def header(w, h, i=0, flags=14, ts=None):
    return struct.pack(
        "<8I4f", 0x31524E4C, w, h, i, 0, flags, 0, 0, i / 60 if ts is None else ts, 1.0, 0.0, 0.0
    )


def model(path, first=None):
    weights = (np.random.default_rng(449).normal(size=316) * 0.12).astype("<f")
    if first is not None:
        weights[0] = first
    weights[-1] = 0.44
    checksum = 2166136261
    payload = weights.tobytes()
    for b in payload:
        checksum = ((checksum ^ b) * 16777619) & 0xFFFFFFFF
    path.write_bytes(struct.pack("<4I", 0x314D4E4C, 1, 316, checksum) + payload)
    return weights


def network(x, m):
    h, w = x.shape[:2]
    padded = np.pad(x, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge")
    blocks = padded.reshape((h + 3) // 4, 4, (w + 3) // 4, 4, 3)
    mean = blocks.mean((1, 3)).repeat(4, 0).repeat(4, 1)[:h, :w]
    p = np.pad(x, ((1, 1), (1, 1), (0, 0)), "edge")
    d = x - 0.25 * (p[1:-1, :-2] + p[1:-1, 2:] + p[:-2, 1:-1] + p[2:, 1:-1])
    f = np.concatenate([x, d, mean], axis=2)
    a = np.maximum(0, f @ m[:108].reshape(12, 9).T + m[108:120])
    b = np.maximum(0, a @ m[120:264].reshape(12, 12).T + m[264:276])
    return b @ m[276:312].reshape(3, 12).T + m[312:315]


@unittest.skipUnless(os.environ.get("LNR_VK_EXE"), "Set LNR_VK_EXE to enable Vulkan tests")
class Vulkan(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1] / ".work"
        if self.root.is_symlink():
            self.fail("unsafe output root")
        self.directory = self.root / ("vktest-" + uuid.uuid4().hex[:10])
        self.directory.mkdir(parents=True)
        self.weights = model(self.directory / "m")
        self.exe = Path(os.environ["LNR_VK_EXE"]).resolve()

    def execute(self, data, mode, debug=1, precision="fp32", repeat=1, ok=True):
        source = self.directory / "frames"
        source.write_bytes(data)
        target = self.directory / uuid.uuid4().hex
        r = subprocess.run(
            [self.exe, "m", "frames", target.name, str(mode), str(debug), precision, str(repeat)],
            capture_output=True,
            text=True,
            cwd=self.directory,
        )
        if not ok:
            self.assertNotEqual(r.returncode, 0)
            return
        self.assertEqual(r.returncode, 0, r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(report["live_alloc_bytes"], 0)
        if debug == 2:
            self.assertFalse(target.exists())
            return report
        return np.fromfile(target, "<f")

    def test_hud(self):
        rgb = np.array([0.25, 0.6, 0.5, 0.0, 0.0, 0.6, 1.0], "<f")
        data = b"".join(header(1, 1, i) + rgb.tobytes() for i in range(2))
        output = self.execute(data, 1).reshape(2, 5, 3)
        np.testing.assert_array_equal(output[:, 3:], np.zeros((2, 2, 3)))
        np.testing.assert_array_equal(output[:, 0], np.tile(rgb[:3], (2, 1)))

    def test_invalid(self):
        for w, ts, depth in [(4097, 0, 0.5), (1, -1, 0.5), (1, 0, 1.2), (1, 0, np.nan)]:
            with self.subTest(w=w, ts=ts, depth=depth):
                row = np.zeros((w, 7), "<f")
                row[:, 5] = depth
                self.execute(header(w, 1, ts=ts) + row.tobytes(), 0, debug=2, ok=False)

    def test_ranges(self):
        x = np.array([0.5, 0.5, 0.5, 32769.0, 0.0, 0.4, 0.0], "<f")
        with self.subTest(motion=True):
            self.execute(header(1, 1) + x.tobytes(), 2, ok=False)
        with self.subTest(model=True):
            model(self.directory / "m", 17)
            x[3] = 0.0
            self.execute(header(1, 1) + x.tobytes(), 2, ok=False)

    def test_duplicate(self):
        a = np.array([0.25, 0.6, 0.5, 0.0, 0.0, 0.6, 0.0], "<f")
        b = a.copy()
        b[1] += 0.05
        one = header(1, 1, 0) + a.tobytes()
        two = header(1, 1, 1) + b.tobytes()
        three = header(1, 1, 2) + a.tobytes()
        self.execute(one + header(1, 1, 0) + b.tobytes(), 2, ok=False)
        normal = self.execute(one + two + three, 2).reshape(3, 5, 3)
        duplicated = self.execute(one + one + two + two + three, 2).reshape(5, 5, 3)
        np.testing.assert_array_equal(duplicated, normal[[0, 0, 1, 1, 2]])

    def test_resize_ring(self):
        rng = np.random.default_rng(273)
        sizes = [(1, 1)] * 2 + [(7, 3)] * 5 + [(19, 27)] * 101 + [(32, 32)] * 9 + [(1, 1)] * 2
        stream = bytearray()
        oracle = []
        b = None
        for i, (h, w) in enumerate(sizes):
            x = rng.random((h, w, 3), dtype="f")
            stream.extend(header(w, h, i, flags=0))
            stream.extend(np.pad(x, ((0, 0), (0, 0), (0, 4))).astype("<f").tobytes())
            delta = network(x, self.weights)
            if i and sizes[i - 1] == sizes[i]:
                a = b
                g = np.ones_like(x)
            else:
                a = np.zeros_like(x)
                g = a
            b = delta + (a - delta) * g * self.weights[-1]
            oracle.append(np.stack([np.clip(x + b, 0, 1), delta, a, g, b]).ravel())
        actual = self.execute(stream, 1)
        err = np.abs(actual - np.concatenate(oracle))
        self.assertLessEqual(err.max(), 0.00005)
        self.assertLessEqual(np.quantile(err, 0.99), 0.00001)
        stats = self.execute(stream, 2, debug=2, repeat=2)
        self.assertEqual(len(stats["frames"]), 2 * len(sizes))

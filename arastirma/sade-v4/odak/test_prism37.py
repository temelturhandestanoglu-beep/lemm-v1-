"""Only invented micro-arrays and C++ syntax. No reserved scene, masks, addresses or pixels."""
from contextlib import ExitStack
import os
import subprocess
import unittest
from unittest.mock import patch

import numpy as np
import prism37 as p


class BeforeFreeze(unittest.TestCase):
    def setUp(self):
        self.guard = ExitStack()
        self.addCleanup(self.guard.close)
        for key in ("_raster", "_ground", "_tiles", "_occluders", "_coordinates", "layers",
                    "line_masks", "_origin", "_camera"):
            self.guard.enter_context(patch.object(p, key, side_effect=AssertionError("closed scene "+key)))

    def test_plan(self):
        doc = p.plan()
        self.assertEqual((doc["frames_per_method_net"], doc["calls_per_method_net"]), (608, 640))
        self.assertEqual(tuple(doc["lengths"].values()), (13, 25))
        self.assertEqual(len(set(doc["scene_sha256"].values())), 2)
        self.assertEqual(p.cases(30), p.cases(60))
        self.assertEqual(tuple(p.parts(k) for k in p.cases(30)), tuple(
            (s, c, g) for s in ("normal", "mirror") for c in ("rgb", "bgr") for g in ("exact", "spill")))
        np.testing.assert_array_equal(p.tick(30, np.arange(13)), p.tick(60, np.arange(0, 25, 2)))
        for fps, t in ((60, -1), (60, 25), (30, 13), (30, 1.5), (48, 0)):
            with self.assertRaises(ValueError):
                p.tick(fps, t)
        with self.assertRaises(ValueError):
            p.parts("normal/bgr")
        with self.assertRaises(ValueError):
            p.scene(24)

    def test_fake_projection(self):
        # Tiny seven-column wrap. The fabricated shifts are not the physical camera.
        with patch.object(p, "W", 7), patch.object(p, "_camera", side_effect=lambda t: 2*t+1):
            x = np.array([0, 2, 6])
            t = np.arange(3)[:, None]
            a = p.screen_x(60, p.CASES[0], x, t)
            b = p.screen_x(60, p.CASES[4], x, t)
            np.testing.assert_array_equal(a, [[6, 1, 5], [4, 6, 3], [2, 4, 1]])
            np.testing.assert_array_equal(a+b, np.full_like(b, 6))
            with self.assertRaises(ValueError):
                p.screen_x(60, p.CASES[0], 7, 1)

    def test_capsule(self):
        x = np.array([-5, -3, 0, 1, 4, 6, 6, 9], np.int64)
        y = np.array([0, 0, 3, -4, 2, 3, 4, 0], np.int64)
        self.assertEqual(p._capsule(x, y, 0, 0, 6, 0, 3).tolist(),
                         [False, True, True, False, True, True, False, True])
        hit = p._capsule(x, y, 0, 0, 6, 3, 2)
        np.testing.assert_array_equal(hit, p._capsule(-x, y, -6, 3, 0, 0, 2))
        np.testing.assert_array_equal(hit, p._capsule(y, x, 0, 0, 3, 6, 2))

    def test_round_once_and_ties(self):
        a = np.array([0, 0, 8, 7, 6, 4, 8], np.int32)
        b = np.array([0, 8, 0, 7, 5, 7, 8], np.int32)
        self.assertEqual(p._winner(a, b).tolist(), [0, 2, 1, 1, 1, 2, 1])
        values = np.array([[7, 8, 24], [10, 11, 32]], np.int32)
        rgb = p._encode(values, np.array([False, True]))
        self.assertEqual(rgb.tolist(), [[0, 1, 2], [0, 1, 2]])
        self.assertEqual(rgb.dtype, np.dtype("u1"))
        prev = np.array([0, 1, 2, 1])
        now = np.array([0, 0, 0, 2])
        self.assertEqual(p._spill(prev, now).tolist(), [False, True, True, False])

    def test_micro_planes(self):
        # Three invented colour samples, unrelated stage positions and a stationary toy camera.
        back = np.array([[[21, 27, 12], [17, 15, 3], [23, 32, 10]]], np.uint8)
        def raster(q, event):
            if not event:
                return back, np.zeros((1, 3), np.uint8), np.zeros((1, 3), np.uint8)
            return (back+1, np.array([[0, 2, 0]]) if q else np.array([[1, 0, 1]]),
                    np.array([[0, 2, 1]]) if q else np.array([[1, 0, 1]]))
        with patch.object(p, "_raster", side_effect=raster), patch.object(p, "_camera", return_value=0), \
                patch.object(p, "_origin", side_effect=lambda q: (0, 5*q, -3*q)):
            frames = [p.planes(60, c, 1) for c in p.CASES]
            a, mv, z = frames[0]
            self.assertEqual(a.shape, (1, 3, 4))
            self.assertTrue(np.all(a[..., 3] == 255))
            self.assertEqual((a.dtype.str, mv.dtype.str, z.dtype.str), ("|u1", "<f2", "<f4"))
            self.assertEqual(mv[..., 0].tolist(), [[0, 3/8, 0]])
            self.assertEqual(z.tolist(), [[.875, .5, .875]])
            self.assertEqual(frames[1][1][..., 0].tolist(), [[-5/8, 3/8, 0]])
            self.assertEqual(p.support(60, p.CASES[0], 1).tolist(), [[True, False, False]])
            for k, (color, vector, depth) in enumerate(frames):
                sy = slice(None, None, -1 if k & 4 else 1)
                rgb = color[:, sy, :3]
                np.testing.assert_array_equal(rgb[..., ::-1] if k & 2 else rgb, a[..., :3])
                np.testing.assert_array_equal(depth[:, sy], z)
                np.testing.assert_array_equal(vector[:, sy, 0], frames[k & 1][1][..., 0]*(-1 if k & 4 else 1))
                self.assertFalse(np.signbit(vector[vector == 0]).any())
                clean = p.planes(60, p.CASES[k], 1, event=False)
                self.assertFalse(clean[1].any())
                self.assertTrue((clean[2] == .875).all())
            self.assertFalse(p.planes(60, p.CASES[1], 0)[1].any())
            # An array of times is only valid for projection, never a frame dump.
            with self.assertRaises(ValueError):
                p.planes(60, p.CASES[0], np.array([0, 1]))

    def test_ages_and_margin(self):
        z = np.zeros((11, 13, 17), np.uint8)
        z[0:2, 2:11, 2:15] = 1
        z[4, 5, 5] = 2
        z[6, 9, 12] = 1
        actual = p._addresses(z, 3, 6)
        expected = []
        for y in range(3, 10):
            for x in range(3, 14):
                history = np.flatnonzero(z[:, y, x])
                if len(history):
                    start = int(history[-1])+1
                    if start+6 <= len(z) and not z[start:, y-2:y+3, x-2:x+3].any():
                        expected.append((x, y, start))
        self.assertEqual(actual.dtype.str, "<i4")
        self.assertEqual(actual.tolist(), [list(r) for r in expected])
        self.assertIn((5, 5, 5), expected)
        self.assertNotIn((12, 9, 7), expected)

    def test_detail_orientation(self):
        xyz = np.array([[x, 10, 1] for x in range(1, 7)]+[[2, 11, 1], [3, 11, 2]], "<i4")
        mask = np.array([0, 1, 0, 0, 0, 1, 0, 0], bool)
        masks = dict(line=mask, background=~mask, dark=np.array([1]*5+[0, 1, 1], bool))
        a = p._pairs(xyz, masks, "x", 14, 9)
        self.assertEqual(a["line"].tolist(), [[1, 0], [1, 2]])
        self.assertEqual(a["dark"].tolist(), [[2, 3], [3, 4]])
        self.assertEqual(len(a["all"]), 5)
        b = p._pairs(xyz, masks, "y", 14, 9)
        self.assertEqual(b["all"].tolist(), [[1, 6]])
        self.assertEqual(b["line"].tolist(), [[1, 6]])
        with self.assertRaises(ValueError):
            p._pairs(xyz, masks, "z", 14, 9)

    def test_cpp_syntax(self):
        preamble = """
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <vector>
struct Frame{uint8_t* mapped; unsigned pitch;};
constexpr unsigned W=368,H=208;
"""
        source = preamble
        for rate in p.RATES:
            fragment = p.scene(rate)
            self.assertNotIn("@", fragment)
            self.assertIn("void paintLab(", fragment)
            source += f"namespace stub{rate}{{constexpr unsigned Length={p.length(rate)};\n"+fragment+"\n}\n"
        subprocess.run([os.getenv("CXX", "g++"), "-std=c++20", "-fsyntax-only", "-x", "c++", "-"],
                       input=source, text=True, check=True)


if __name__ == "__main__":
    unittest.main()

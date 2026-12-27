"""Yalnız yapay dikdörtgenler. Üreticiyi, koşucuyu veya ayrılmış sahneyi açmaz."""
import sys
import unittest
from unittest.mock import patch

import numpy as np

import prismscore37 as P


class Small:
    # Gerçek kapsama şartını da sınamak için 34 × 32 ortak adres.
    W, H = 44, 42
    length = staticmethod(lambda fps: 10)

    def coordinates(self, fps, case):
        y, x = np.mgrid[5:37, 5:39]
        return np.stack([x.ravel(), y.ravel(), np.where(y < 18, 1, 4).ravel()], 1).astype("<i4")

    def screen_x(self, fps, case, x, t):
        return self.W-1-x+np.zeros_like(t)

    def line_masks(self):
        _, x = np.indices((self.H, self.W))
        return dict(line=x%2 == 0, background=x%2 == 1, hair=x%2 == 0, plant=x < 0)

    def groups(self, fps, case):
        x, y, t = self.coordinates(fps, case).T
        return dict(even=t%2 == 0, odd=t%2 == 1, phase1=y < 16, phase5=y >= 16, fixed=x > 0,
                    pulse=x < 0, **{k: v[y, x] for k, v in self.line_masks().items()})

    def detail_pairs(self, fps, case, axis):
        grid = np.arange(32*34).reshape(32, 34)
        e = np.stack([grid[:, :-1], grid[:, 1:]], -1) if axis == "x" else np.stack([grid[:-1], grid[1:]], -1)
        t = self.coordinates(fps, case)[:, 2]
        a = e.reshape(-1, 2)
        a = a[t[a[:, 0]] == t[a[:, 1]]]
        b = a.copy() if axis == "x" else a[:0]
        b[b[:, 0]%2 == 0] = b[b[:, 0]%2 == 0, ::-1]
        return dict(all=a, dark=a[:0], line=b)

    def planes(self, fps, case, i, event=False):
        assert not event
        y, x = np.indices((self.H, self.W))
        rgba = np.stack([x, y, np.full_like(x, i), np.full_like(x, 255)], -1).astype(np.uint8)
        return rgba, np.zeros((*x.shape, 2), "<f2"), np.ones(x.shape, "<f4")


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.p = Small()
        self.names = ["V3", "mast", "fake"]
        self.raw = np.zeros((3, 2, 10, 42, 44, 3), np.uint8)
        self.raw[2, 0, 4, 20, 33] = [3, 1, 1]
        self.raw[2, 0, 5, 20, 33] = [0, 1, 0]
        self.raw[2, 0, 4, 0, 0] = 255
        self.signs = {k: P.digest(a) for k, a in zip(self.names, self.raw)}
        self.pins = [[P.digest(a) for a in self.p.planes(30, "", i)] for i in range(10)]

    def score(self, audit=False):
        return P.score_case(self.p, 30, "", self.names, self.raw, self.signs, self.pins, audit)

    def test_full_small(self):
        with patch.dict(sys.modules, {"prism37": None, "prismrun37": None}):
            rec, (_, a) = self.score()
            second, (_, b) = self.score(True)
        self.assertEqual(rec, second)
        self.assertTrue(np.array_equal(a["fake"], b["fake"]))
        self.assertEqual(rec["n"], 1088)
        self.assertEqual(rec["starts"], [13*34, 0, 0, 19*34, 0, 0, 0, 0, 0])
        f = rec["scores"]["fake"]["all"]
        self.assertEqual(f["absolute"], [5, 1, 0, 0, 0, 0])
        self.assertEqual(f["squared"][:2], [11, 1])
        self.assertEqual(f["chroma"][:2], [4, 2])
        self.assertEqual(f["movement"], [10, 1, 0, 0, 0])
        self.assertAlmostEqual(rec["means"]["fake"]["temporal"], (11/(15*1088))**.5)
        self.assertEqual(rec["regressions"]["fake"]["new"]["scene_colour"], 1)
        self.assertEqual(rec["groups"]["even"]["colour"]["added"]["fake"], 1)
        self.assertEqual(rec["groups"]["even"]["contrasts"]["mast/fake"]["absolute"]["delta"], 6)
        self.assertEqual(rec["groups"]["plant"]["n"], 0)
        self.assertIsNone(rec["detail"]["y"]["line"]["sums"])
        self.assertIsNone(rec["groups"]["pulse"]["means"])
        self.assertEqual(rec["peaks"]["fake"]["worst"]["pixel"]["x"], 10)
        self.assertEqual(rec["peaks"]["fake"]["worst_step"]["patch"]["delta"], 10)

    def test_projection(self):
        rng = np.random.default_rng(88)
        a = rng.integers(256, size=(2, 11, 8, 6, 3), dtype=np.uint8)
        t = rng.integers(11, size=(6, 20))
        x = rng.integers(6, size=(6, 20))
        y = rng.integers(8, size=20)
        out = P.gather(a, t, y, x)
        self.assertTrue(np.array_equal(out, P.gather(a, t, y, x, True)))
        self.assertTrue(np.array_equal(out[1, 4, 17], a[1, t[4, 17], y[17], x[4, 17]]))

    def test_clean_contrast(self):
        a = np.array([[[255, 0, 0], [0, 255, 0]]], np.uint8)
        x = P.detail_fields(a, np.array([[0, 1]]))
        self.assertEqual(x.tolist(), [[[510, 255]]])
        stats = P.contrast(x, -x)
        self.assertTrue(stats["reversed"].all() and stats["rg_flip"].all() and stats["bg_flip"].all())
        self.assertEqual(int(stats["error_sq"][0, 0]), 4*(510**2+255**2))
        self.assertTrue(P.contrast(x, np.zeros_like(x))["erased"].all())

    def test_physical_time(self):
        xyz = np.array([[9, 8, 1], [10, 8, 2]], np.int32)
        low = np.zeros((2, 6, 2, 3), np.uint8)
        high = low.copy()
        low[0, :, :, 0] = (np.arange(6)[:, None]+xyz[:, 2])*2
        high[0, :, :, 0] = np.arange(6)[:, None]+xyz[:, 2]
        d = P.matched((xyz, {"a": low}), (xyz, {"a": high}), 16, 16)
        # 2,4,6 ve 4,6. İki konum ayrı tutulur.
        self.assertEqual((d["n"], d["transitions"]), (5, 3))
        self.assertEqual(d["scores"]["a"]["30"]["movement"], 12)
        self.assertEqual(d["scores"]["a"]["60-30"]["squared"], 0)
        sep = P.matched((xyz, {"a": low}), (xyz+1, {"a": high}), 16, 16)
        self.assertIsNone(sep["scores"]["a"]["30"]["mae"])

    def test_swap(self):
        xyz = np.array([[7, 8, 2]], np.int32)
        a = np.zeros((2, 6, 1, 3), np.uint8)
        a[0, 1, 0, 0] = 20
        x, y = (xyz, {"m": a}), (xyz, {"m": a[..., ::-1]})
        self.assertEqual(P.factor(x, y, True)["methods"]["m"]["residual_difference"]["squared"], 0)
        self.assertEqual(P.factor(x, y, False)["methods"]["m"]["residual_difference"]["squared"], 800)

    def test_guide(self):
        xyz = np.array([[9, 8, 5]], np.int32)
        base = np.zeros((2, 6, 1, 3), np.uint8)
        other = base.copy()
        other[0, 3, 0, 0] = 2
        rec = P.twin((xyz, {"m": base}), (xyz, {"m": other}), 30)["m"]
        self.assertEqual(rec["residual"]["entry"]["squared"], 4)
        self.assertEqual(rec["residual"]["still"]["movement"], 4)
        self.assertEqual(rec["bare"]["all"]["squared"], 0)
        with self.assertRaises(ValueError):
            P.twin((xyz, {"m": base}), (xyz+1, {"m": other}), 30)

    def test_reject(self):
        with patch.dict(self.signs, fake="changed"), self.assertRaises(ValueError):
            self.score()
        self.pins[1][0] = "changed"
        with self.assertRaisesRegex(ValueError, "SHA"):
            self.score()
        xyz = self.p.coordinates(30, "")
        with patch.object(self.p, "coordinates", return_value=xyz[:999]), self.assertRaises(ValueError):
            P.address(self.p, 30, "")
        with patch.object(self.p, "coordinates", return_value=xyz[::-1]), self.assertRaises(ValueError):
            P.address(self.p, 30, "")

    def test_header(self):
        d = dict(version=3, strength=3., size=[368, 208], names=self.names, candidate="fake",
                 methods=[dict(name=m) for m in self.names], frames=3648, calls=3840,
                 files={"base": {}, "alt": {}}, prepared_sha256="p", sources={"f": "h"})
        self.assertEqual(P.header(d, {"f": "h"}, "p"), self.names)
        for key, value in (("calls", 3839), ("candidate", "V3"), ("prepared_sha256", "z"), ("files", {})):
            with patch.dict(d, {key: value}), self.assertRaises(ValueError):
                P.header(d, {"f": "h"}, "p")


if __name__ == "__main__":
    unittest.main()

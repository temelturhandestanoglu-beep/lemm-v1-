"""Sabit RGB8 örnekleri ve kayıtlı alt ağ çözümlemesi."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

import numpy as np

F = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("fringe36.py"))))


class Fringe(unittest.TestCase):
    def test_signed_pair(self):
        p = np.zeros((2, 6, 1, 3), np.uint8)
        p[0, 0, 0] = [255, 30, 3]
        p[1, 1, 0] = [255, 0, 4]
        f = F.fields(p)
        self.assertEqual(f.step[0, 0].tolist(), [-510, -30, -7])
        self.assertEqual(f.energy[0, 0], 510**2+30**2+7**2)
        self.assertEqual(f.hue[0, 0].tolist(), [-225, 27])
        with self.assertRaises(ValueError):
            F.fields(p.astype(np.int8))

    def test_boxes(self):
        a = np.array([(x, y, 1) for y in range(3, 8) for x in range(3, 8)])
        self.assertEqual(F.boxes(a).tolist(), [list(range(25))])
        self.assertEqual(len(F.boxes(a[1:])), 0)
        a[0, 2] = 2
        self.assertEqual(len(F.boxes(a)), 0)
        with self.assertRaises(ValueError):
            F.boxes(np.vstack([a, a[1]]))

    def test_patch_tie(self):
        xyz = np.array([(x, y, 2-(x > 8)) for y in range(3, 8) for x in (*range(3, 8), *range(9, 14))])
        energy = np.zeros((5, len(xyz)), np.int64)
        energy[0, 0] = energy[1, 5] = 8
        self.assertEqual(F.peak(xyz, energy, F.boxes(xyz)),
                         dict(x=11, y=5, age=3, frame=3, delta=8))

    def test_support(self):
        b = F.scene()
        xyz, i, meta = F.fixture(b)
        self.assertEqual([i, xyz[i].tolist(), meta["previous_far_samples"]], [1697, [259, 82, 1], 13])
        frame = b.planes(F.CASE, 1)[0]
        for x, y in ((259, 82), (260, 83)):
            self.assertEqual(F.support(frame, x, y)["flat_at"], [[260, 82]])
        self.assertEqual(F.support(frame, 260, 82)["flat_at"], [])

    def test_archive(self):
        d = json.loads(F.OUT.read_bytes())
        self.assertEqual(list(d["archives"]), list(F.TAGS))
        self.assertEqual(d["docs_sha256"], F.DOCS)
        self.assertEqual(len(d["methods"]), 49)
        for k in ("mast", "davit", "cleat"):
            m = d["methods"][k]
            self.assertEqual(m["step"][0], [-36, 5, 4])
            self.assertEqual(m["movement"], [1337, 38, 0, 0, 0])
            self.assertEqual(m["bare"], [[12, 36, 72]]*6)
            self.assertEqual(m["event"][1:], d["methods"]["pinion"]["event"][1:])
            self.assertEqual(m["patch"], sum(r["energy"][k] for r in d["patch"]))
            self.assertEqual(m["patch"], 3403)
        self.assertEqual(d["methods"]["V3"]["movement"][0], 10)
        self.assertEqual(d["vs"]["mast"]["pinion"]["patch"]["net"], 1435)
        self.assertEqual({t["methods"]["pinion"]["energy"] for t in d["twins"].values()}, {11})


if __name__ == "__main__":
    unittest.main()

"""Dış resim, ağ ve OpenCV gerektirmeyen dizi sınamaları."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import scenes as s


class SceneTests(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)
        shape = (3, 2, 1, 2)
        p = patch.object(s, "SHAPE", shape)
        p.start()
        self.addCleanup(p.stop)
        self.x = np.arange(36, dtype="u1").reshape(shape + (3,))
        self.mv = np.arange(24, dtype="<f2").reshape(shape + (2,))
        self.pins = {"S0": {
            name: {"x": hashlib.sha256(self.x[i].tobytes()).hexdigest(),
                   "mv": hashlib.sha256(self.mv[i].tobytes()).hexdigest()}
            for i, name in enumerate(s.NAMES)
        }}

    def check(self):
        return s.validate("S0", s.NAMES, self.x, self.mv, self.pins)

    def test_reference_identity(self):
        self.assertEqual({name: s.sha(s.REF / name) for name in s.PINS}, s.PINS)
        self.assertEqual(s.NAMES, ("witcher3", "satranc", "kar"))
        for group in s.SETS:
            for n in s.NAMES:
                self.assertEqual(set(s.read(s.REF / "karma.json")[group][n]), {"x", "mv"})

    def test_roundtrip(self):
        file = self.folder / "S0.npz"
        np.savez_compressed(file, ad=s.NAMES, x=self.x, mv=self.mv)
        self.assertEqual(s.load(file, "S0", self.pins), self.pins["S0"])
        np.savez_compressed(file, ad=s.NAMES, x=self.x, mv=self.mv, extra=0)
        with self.assertRaises(ValueError):
            s.load(file, "S0", self.pins)

    def test_changed_pixel(self):
        self.x[2, -1, -1, -1, -1] ^= 1
        with self.assertRaisesRegex(ValueError, "S0/kar"):
            self.check()

    def test_motion_sign_bit(self):
        self.mv[0, 0, 0, 0, 0] = -0.0
        with self.assertRaisesRegex(ValueError, "S0/witcher3"):
            self.check()

    def test_dimensions(self):
        self.x = self.x[:, :, :, :, :2]
        with self.assertRaisesRegex(ValueError, "RGB8"):
            self.check()

    def test_precision(self):
        self.mv = self.mv.astype("f4")
        with self.assertRaisesRegex(ValueError, "RG16F"):
            self.check()

    def test_wrong_order_or_substitute(self):
        for names in (s.NAMES[::-1], s.SOURCES, (*s.NAMES[:2], "waw_renk")):
            with self.assertRaises(ValueError):
                s.validate("S0", names, self.x, self.mv, self.pins)

    def test_corrupt_input(self):
        name = s.read(s.REF / "kaynaklar.json")[s.NAMES[0]]["dosya"]
        (self.folder / name).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "witcher3"):
            s.sources(self.folder)

    def test_altered_record(self):
        for group in s.SETS:
            np.savez(self.folder / f"{group}.npz", ad=s.NAMES, x=self.x, mv=self.mv)
        pins = dict.fromkeys(s.SETS, self.pins["S0"])
        data = s.report(self.folder, {}, pins)
        data["excluded"] = []
        path = self.folder / "scenes.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        (self.folder / "karma.json").write_text(json.dumps(pins), encoding="utf-8")
        with (patch.object(s, "sources", return_value={}),
              patch.object(s, "REF", self.folder),
              self.assertRaisesRegex(ValueError, "Sahne kaydı")):
            s.verify(self.folder, self.folder)


if __name__ == "__main__":
    unittest.main()

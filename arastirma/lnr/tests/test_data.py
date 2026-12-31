import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from data.scenes import FAMILIES, _check, _render, generate, recipes, verify


class Scenes(unittest.TestCase):
    def test_disjoint_recipes(self):
        # Read only metadata. Do not generate a locked frame.
        rows = [r for split in FAMILIES for r in recipes(split, False)]
        for key in ("asset", "camera", "seed"):
            self.assertEqual(len(set(r[key] for r in rows)), len(rows))
        for family in set(r["family"] for r in rows):
            self.assertEqual(len({r["split"] for r in rows if r["family"] == family}), 1)

    def test_visibility_and_registration(self):
        spec = next(r for r in recipes("train", False) if r["asset"] == "slate-2")
        d = _render(spec)
        _check(d, spec)
        self.assertTrue(np.any(d["valid"]))
        first = d["age"] == 1
        self.assertTrue(np.any(first))
        self.assertFalse(d["valid"][first].any())
        np.testing.assert_array_equal(d["old"][first], np.roll(d["x"], 1, 0)[first])
        self.assertFalse(d["valid"][d["event"] > 0].any())
        np.testing.assert_array_equal(d["x"][d["hud"] > 0], d["t"][d["hud"] > 0])
        for key in ("t", "bt"):
            d[key] = np.roll(d[key], 1, axis=2)
        with self.assertRaises(ValueError):
            _check(d, spec)

    def test_manifest(self):
        work = Path(".work")
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            files = generate(root, "dev", True)
            self.assertEqual(verify(root), {"dev": 2})
            self.assertEqual(files, generate(root, "dev", True))
            spec = next(recipes("dev", True))
            with np.load(files[0]) as d:
                for name, value in _render(spec).items():
                    np.testing.assert_array_equal(d[name], value)
            manifest = root / "dev" / "manifest.json"
            data = json.loads(manifest.read_text())
            data["scenes"][0]["split"] = "train"
            manifest.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                verify(root)
            data["scenes"][0]["split"] = "dev"
            manifest.write_text(json.dumps(data))
            with files[0].open("ab") as h:
                h.write(b"wrong")
            with self.assertRaises(ValueError):
                verify(root)

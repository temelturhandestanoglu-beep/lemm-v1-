import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import silver32 as s
TMP = Path(__file__).resolve().parents[1] if ".work" in Path(__file__).parts else s.ROOT/".work"


def scores():
    values = {"valid_pixels":500}
    for prefix in ("r","repeat"):
        for region in ("static","moving"):
            p = prefix+"_"+region+"_"
            for key in s.DISTANCES:
                values[p+key] = 0.0
                values[p+"x_"+key] = .03
            for k in ("n","protect_n","shadow_n","effect_n"):
                values[p+k] = 100
            for k in s.BOUNDS:
                values[p+k] = float(k in ("gain","energy","cos"))
    return values


class Silver(unittest.TestCase):
    def test_synthetic_never_real(self):
        self.assertEqual(s.batch([],s.DEFAULT)["status"],s.NONE)
        with tempfile.TemporaryDirectory(dir=TMP) as t:
            root = Path(t)
            self.assertEqual(len(s.batch([root],s.DEFAULT)["rejected"][0]["missing"]),10)
            (root/"capture.json").write_text(json.dumps(dict(synthetic=True)))
            for k in s.FILES[1:]:
                (root/k).write_bytes(b"synthetic")
            row = s.batch([root],s.DEFAULT)
            self.assertEqual(row["status"],s.NONE)
            self.assertIn("sentetik",row["rejected"][0]["reason"])

    def test_incomplete_and_weak(self):
        rows = [scores() for _ in range(8)]
        self.assertEqual(s.decide(rows[:7])["status"],s.UNKNOWN)
        self.assertEqual(s.decide(rows)["status"],s.PASS)
        rows[-1]["r_static_protect_n"] = 63
        self.assertEqual(s.decide(rows)["status"],s.UNKNOWN)
        rows[-1] = scores()
        rows[-1]["r_moving_cos"] = None
        self.assertEqual(s.decide(rows)["status"],s.UNKNOWN)

    def test_repeat_floor_and_adverse_sign(self):
        rows = [scores() for _ in range(8)]
        rows[0]["repeat_static_mae"] = .009
        self.assertEqual(s.decide(rows)["status"],s.UNKNOWN)
        rows[0] = scores()
        rows[2]["r_static_gain"] = .89
        self.assertEqual(s.decide(rows)["status"],s.FAIL)
        rows[2] = scores()
        rows[2]["r_moving_contrast"] = .008
        self.assertEqual(s.decide(rows)["status"],s.FAIL)

    def test_a1_schema_fixture(self):
        # All fixtures explicitly synthetic, only schema validation runs.
        import importlib.util
        from measure2 import reference_inventory
        import sys
        sys.path.insert(0,str(s.ROOT.parent))
        try:
            path = s.ROOT.parent/"tests/test_reference.py"
            spec = importlib.util.spec_from_file_location("_a1_test_fixture",path)
            a1 = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(a1)
            with tempfile.TemporaryDirectory(dir=TMP) as t:
                p = Path(t)
                data = a1.fixture(p)
                data.update(synthetic=True)
                a1.manifest(p,data)
                stats = reference_inventory(p,lambda d:d["x"])
                self.assertTrue(stats["structural_check"])
                self.assertEqual(s.batch([p],s.DEFAULT)["status"],s.NONE)
                q = json.loads((p/"repeat.json").read_text())
                q["rows"][-1]["pass_path"] = 6
                (p/"repeat.json").write_text(json.dumps(q))
                a1.manifest(p,data)
                self.assertFalse(reference_inventory(p)["structural_check"])
                (p/"x.npy").write_bytes(b"broken")
                self.assertFalse(reference_inventory(p)["structural_check"])
        finally:
            sys.path.pop(0)

"""Read only the anonymized numerical evidence, never launch a client."""
from pathlib import Path
import json,hashlib
import unittest

BASE=Path(__file__).resolve().parents[1]


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=(BASE/"evidence/taa.json").read_text()
        cls.d=json.loads(cls.raw)

    def test_identity(self):
        self.assertTrue(self.d["complete"])
        self.assertEqual(self.d["model"],self.d["installed"]["weights.lnr"])
        for name in ("route6.py","capture.py","ON-KAYIT.md"):
            self.assertEqual(self.d["sources"][name],hashlib.sha256((BASE/name).read_bytes()).hexdigest())
        self.assertNotIn("/workspace/",self.raw)
        self.assertNotIn("XAUTHORITY",self.raw)

    def test_scope(self):
        self.assertIsNone(self.d["ci"])
        self.assertEqual(self.d["same_X"],{"g32":0,"e32":0})
        self.assertEqual(self.d["decision"],"diagnostic")
        mean=self.d["groups"]["g32"]["mean"]
        for name,value in (("X",.006200),("F",.005937),("live",.008281),("s32",.031490)):
            self.assertLess(abs(mean[name]["mae"]-value),1e-6)

    def test_opaque_alpha_regression_remains_visible(self):
        for g in self.d["groups"].values():
            for level in g["levels"].values():
                self.assertEqual(len(level["frames"]),3)
                for f in level["frames"]:
                    self.assertTrue(f["valid"])
                    self.assertEqual(set(f["hashes"]),set("XDBUTYZP"))
                    self.assertGreater(f["alpha"]["max"]["XD"],0)
                    self.assertEqual(max(f["rgb8_max"].values()),0)
                    self.assertLessEqual(f["cpu_python_max"],1)
                    if g["live_model"]=="r17":
                        self.assertLessEqual(f["expected_max"],1)
                        self.assertGreaterEqual(f["center"],64)
                    for band in f["band_errors"].values():
                        self.assertAlmostEqual(band["dc_mse"]+band["detail_mse"],band["total_mse"],places=10)

    def test_separate_alpha_client(self):
        data=json.loads((BASE/"evidence/alpha.json").read_text())
        self.assertTrue(data["complete"])
        self.assertEqual(data["model"],self.d["model"])
        self.assertEqual(data["changed"],["game/bridge.cpp","game/target.h"])
        for group in data["groups"].values():
            self.assertNotEqual(group["identity"]["binary"],self.d["installed"]["neverball"])
            self.assertEqual(len(group["frames"]),3)
            for f in group["frames"]:
                self.assertEqual(f["bits"]["V"],[0,8])
                self.assertEqual(f["bits"]["D"],[0,0])
                self.assertEqual(f["XV_rgb"],0)
                self.assertGreater(f["XV_alpha"],0)
                self.assertEqual(max(f["alpha"]["max"].values()),0)
                for x,y in ("XD","XB","TU","ZP"):
                    self.assertEqual(f["hashes"][x],f["hashes"][y])

"""R42, revision 14, stand-alone local X11 and CPU checks."""
from pathlib import Path
import gzip
import json
import unittest
if __package__:
    from . import high_probe14 as h
else:
    import high_probe14 as h

HERE=Path(__file__).resolve().parent
SHA="073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e"


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=json.loads(gzip.decompress((HERE/"r42-high.json.gz").read_bytes()))
        cls.runs=cls.d["runs"]
        cls.extra=json.loads((HERE/"r42-context.json").read_bytes())

    def test_binding(self):
        d=self.d
        self.assertEqual(d["plan"]["script"],h.sha(Path(h.__file__)))
        self.assertEqual(d["plan"]["helper"],h.sha(Path(h.global_panel.__file__)))
        self.assertTrue(d["exclusive"] and d["receipt_verified_before_after"])
        self.assertEqual((d["build"]["spec"]["name"],d["build"]["spec"]["version"]),("r42",14))
        self.assertEqual(d["build"]["spec"]["sha256"],SHA)
        self.assertNotEqual(d["build"]["installed_binary"],d["build"]["executable"])
        self.assertEqual(d["plan"]["trials"],[list(v) for v in h.PLAN])
        self.assertEqual(set(self.runs),{k+str(w) for k,w in h.PLAN})
        self.assertIsNone(d["performance"])
        self.assertIsNone(d["hardware"])

    def test_context(self):
        q=self.extra
        self.assertEqual(q["model"],SHA)
        self.assertEqual(q["sources"]["r42_context.py"],h.sha(HERE/"r42_context.py"))
        self.assertEqual(q["meter"],self.d["build"]["global_meter"])
        self.assertFalse(q["meter"]["responds_to_context"])
        self.assertEqual(q["fractional"]["reason"],"No fractional mixture")
        self.assertEqual(len(q["rows"]),25)
        self.assertTrue(all(m["bitwise_equal"] for m in q["rows"].values()))
        self.assertEqual(len({m["tile"] for m in q["rows"].values()}),1)
        self.assertTrue(.25<q["rows"]["step6"]["ratio"]<.75)
        for color in ("warm","blue"):
            self.assertEqual(q["rows"][color]["ratio"],1.)
            self.assertEqual(q["rows"][color]["changed_pixels"],256)
            self.assertGreater(q["rows"][color]["crop_peak"],.4)

    def test_recovery(self):
        all_count=active=0
        for key in ("safe1920","safe2560","recover1920","recover2560"):
            r=self.runs[key]
            self.assertTrue(r["all_checked"])
            seq=r["samples"]
            self.assertEqual(len(seq),r["play"])
            self.assertEqual(len(seq),7 if key.startswith("safe") else 4)
            if key.startswith("safe"):
                self.assertEqual(r["first_resumed"],seq[5]["frame"])
                self.assertEqual([s["width"] for s in seq],[320,320,r["size"][0],r["size"][0],320,320,r["size"][0]])
            self.assertGreaterEqual(len({s["tick"] for s in seq if
                  s["tick"]>0 and s["on"] and s["width"]==r["size"][0]}),2)
            for i,s in enumerate(seq):
                all_count+=1
                self.assertTrue(s["valid"] and s["aligned"] and s["xy_alpha"] and s["context"])
                self.assertEqual(s["error"],0)
                self.assertEqual(s["hashes"]["Z"],s["hashes"]["P"])
                self.assertEqual(s["on"],i>0)
                if s["on"]:
                    active+=1
                    self.assertGreaterEqual(s["visible_center"],64)
                    self.assertLessEqual(s["cpu_center_code"],1)
                    self.assertTrue(0<=s["scene_ratio"]<=1)
                else:
                    self.assertEqual(s["hashes"]["X"],s["hashes"]["Y"])
        self.assertEqual((all_count,active),(22,18))

    def test_negative(self):
        self.assertFalse(self.runs["skip2560"]["all_checked"])
        self.assertFalse(self.runs["late1920"]["all_checked"])
        bad=self.runs["late1920"]["samples"][3]
        self.assertEqual((bad["width"],bad["xw"]),(1920,320))
        self.assertIsNone(bad["zp_rgb_max"])

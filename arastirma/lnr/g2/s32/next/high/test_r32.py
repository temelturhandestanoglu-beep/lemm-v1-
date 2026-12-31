"""R32 diagnostics on a private display. No physical GPU or timing claim."""
import gzip
import json
import unittest
from pathlib import Path
try:
    from high import high_probe as h
except ModuleNotFoundError:
    import high_probe as h

ROOT=Path(__file__).resolve().parent
if not (ROOT/"r32-high.json.gz").is_file():
    ROOT=ROOT.parent


class R32(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads(gzip.decompress((ROOT/"r32-high.json.gz").read_bytes()))
        cls.rows=cls.data["runs"]

    def test_snapshot(self):
        q=self.data
        self.assertEqual(q["plan"]["script"],h.sha(Path(h.__file__)))
        self.assertEqual(q["plan"]["helper"],h.sha(Path(h.global_panel.__file__)))
        self.assertTrue(q["snapshot"]["verified"] and q["snapshot"]["rebound_inode"])
        self.assertEqual(q["build"]["package"],q["snapshot"]["package"])
        self.assertEqual(q["build"]["spec"]["name"],"r32")
        self.assertEqual(q["build"]["spec"]["sha256"],
             "17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063")
        self.assertNotEqual(q["build"]["executable"],q["build"]["installed_binary"])
        self.assertEqual(q["build"]["installed_binary"],q["snapshot"]["files"]["neverball"])
        self.assertEqual(set(self.rows),{k+str(w) for k,w in h.PLAN})

    def test_registered_meter_limits(self):
        q=self.data
        self.assertFalse(q["build"]["global_meter"]["responds_to_context"])
        self.assertEqual(q["fractional"]["reason"],"No fractional mixture")
        self.assertIsNone(q["fractional"]["ratio"])
        extra=q["exploratory"]["rows"]
        self.assertEqual(len(extra),8)
        self.assertTrue(all(p["ratio"]==0 and p["bitwise_equal"] for p in extra))

    def test_negative(self):
        skip=self.rows["skip2560"]
        self.assertFalse(skip["all_checked"])
        self.assertEqual(len(set(r["tick"] for r in skip["samples"] if r["on"])),1)
        late=self.rows["late1920"]
        self.assertFalse(late["all_checked"])
        p=late["samples"][3]
        self.assertEqual((p["width"],p["xw"]),(1920,320))
        self.assertIsNone(p["zp_rgb_max"])

    def test_measured(self):
        count=active=0
        for key in ("recover1920","recover2560","safe1920","safe2560"):
            session=self.rows[key]
            self.assertTrue(session["all_checked"])
            self.assertIsNone(session["performance"])
            self.assertIsNone(session["hardware"])
            if key.startswith("safe"):
                self.assertEqual(session["first_resumed"],session["samples"][5]["frame"])
            for r in session["samples"]:
                count+=1
                self.assertTrue(r["valid"] and r["aligned"] and r["xy_alpha"])
                self.assertEqual(r["hashes"]["Z"],r["hashes"]["P"])
                if r["on"]:
                    active+=1
                    self.assertEqual(r["scene_ratio"],0.)
                    self.assertLessEqual(r["cpu_center_code"],1)
                    self.assertGreaterEqual(r["visible_center"],64)
                else:
                    self.assertEqual(r["hashes"]["X"],r["hashes"]["Y"])
        self.assertEqual((count,active),(22,18))

    def test_additional_color_sweep(self):
        q=json.loads((ROOT/"r32-context.json").read_text())
        self.assertEqual(q["model"],self.data["build"]["spec"]["sha256"])
        self.assertEqual(q["meter"],self.data["build"]["global_meter"])
        rows=q["rows"]
        self.assertEqual(len(rows),25)
        self.assertEqual(len(set(v["tile"] for v in rows.values())),1)
        self.assertTrue(all(v["bitwise_equal"] for v in rows.values()))
        self.assertEqual(rows["blue"]["ratio"],1.)
        self.assertEqual(rows["warm"]["changed_pixels"],16*16)
        self.assertGreater(rows["warm"]["crop_peak"],.4)
        self.assertTrue(.25<rows["step6"]["ratio"]<.75)

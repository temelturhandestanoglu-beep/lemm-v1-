"""Bayt düzeni ve gerçek yakalamanın temel özdeşlikleri."""
import importlib.util
import json
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location("probe26_local", Path(__file__).with_name("probe26.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class Probe26(unittest.TestCase):
    def test_float_bytes(self):
        encoded = np.zeros((2, 12, p.TOP+1, p.WIDTH, 3), np.uint8)
        values = np.array([123.25, 1., -2.5, 1/65025, -0., 12345.625], dtype="<f4")
        for i, raw in enumerate(values.view(np.uint8).reshape(-1, 4)):
            encoded[1, 6, 1, (i//3)*4:(i//3+1)*4, i % 3] = raw
        decoded = p.unpack(encoded.tobytes())
        self.assertEqual(values.tobytes(), decoded[1, 6, 1, :len(values)].tobytes())
        with self.assertRaises(ValueError):
            p.read_values(decoded[0, 6, 1])

    def test_stride(self):
        text = """int main(
for(int s=0;s<2;s++)for(int e=0;e<4;e++)
savePair(out,mask,a,b);
frames==192*count
 frames 8 scenes 0 locked"""
        h = p.host(text)
        self.assertIn("rgb[t][3*(y*W+x)]", h)
        self.assertIn("frames==24*count", h)

    def test_movement(self):
        pair = np.zeros((2, 6, 1, 3), np.uint8)
        pair[0, :2, 0] = [[255, 3, 7], [3, 18, 21]]
        pair[1, :, 0] = [4, 18, 21]
        self.assertEqual(int(p.movement(pair)[0, 0]), 63925)

    def test_capture(self):
        doc = json.loads(p.RECORD.read_text())
        self.assertEqual(p.digest(p.CAPTURE), p.CAPTURE_SHA)
        pins = doc["pins"]
        self.assertEqual(pins["probe26.py"], p.digest(Path(p.__file__)))
        reference = json.loads(p.CAPTURE.read_text())["files"]["alt"]["cases"][p.CASE]["echo"]
        self.assertEqual(doc["original_sha256"], reference)
        self.assertEqual(doc["probe_sha256"], reference)
        self.assertEqual(doc["equal_bytes"], 36*p.N)
        self.assertEqual(len(doc["records"]), p.TOP+1)
        for case in doc["records"]:
            self.assertEqual(len(case["samples"]), 4)
            for s in case["samples"]:
                self.assertEqual(s["frame"], case["start"]+s["age"]-1)
                d = s["values"]
                self.assertEqual(d["marker"], 123.25)
                for chan in p.CHANNELS:
                    val = lambda name: d[name+"."+chan]
                    self.assertAlmostEqual(val("raw")-val("input"), val("observed"), delta=1e-7)
                    if not d["goT"]:
                        self.assertIsNone(val("nextT"))
                        continue
                    self.assertEqual(val("obsT"), val("observed"))
                    self.assertEqual(val("inputT"), val("input"))
                    self.assertAlmostEqual(d["floorT"], 1/255**2, delta=1e-10)
                    v = lambda x: x*(1.-x)+d["floorT"]
                    den = val("normT")
                    self.assertAlmostEqual(v(val("inputT")), den, delta=1e-7)
                    exp = val("obsT") * (v(val("xT"))/den if d["slot"] else 1)
                    np.testing.assert_allclose(val("d_initial"), exp, rtol=1e-6, atol=1e-8)
                    if not d["trustT"] and not d["accepted"]:
                        self.assertEqual(val("d_initial"), val("dT"))
                        np.testing.assert_allclose(val("gainL"), val("obsT")/den, rtol=1e-6, atol=1e-8)
                    second = val("obsT") if d["trustT"] else val("gainL")*v(val("first"))
                    np.testing.assert_allclose(val("nextT"), second, rtol=1e-6, atol=1e-8)

    def test_main_and_other_losses(self):
        rows = json.loads(p.RECORD.read_text())["records"]
        sample = rows[0]
        self.assertEqual((sample["x"], sample["y"], sample["start"]), (193, 112, 5))
        self.assertEqual((sample["movement"]["echo"], sample["movement"]["V3"]), (63925, 41))
        self.assertEqual([s["rgb8"] for s in sample["samples"]],
                         [[255, 3, 7], [3, 18, 21], [4, 18, 21], [4, 18, 21]])
        self.assertEqual([s["values"]["goT"] for s in sample["samples"]], [1, 1, 0, 0])
        first = [row["samples"][0]["values"] for row in rows[:p.TOP]]
        for v in first:
            self.assertEqual(tuple(v[k] for k in ("goT", "slot", "trustT", "candidate", "accepted")),
                             (1, 1, 0, 1, 0))
            self.assertGreater(v["pred_error"], .5/255.)
            self.assertGreater(v["gainL.r"], 1.)
        self.assertEqual(sum(v["inputT.r"] == 0 for v in first), 5)
        self.assertEqual(sum(v["first.r"] == 1 for v in first), 1)
        self.assertEqual(sum(v["second.r"] == 1 for v in first), 6)
        self.assertEqual((rows[-1]["x"], rows[-1]["y"]), p.EXTRA)
        self.assertEqual([s["values"]["goT"] for s in rows[-1]["samples"][:2]], [0, 0])


if __name__ == "__main__":
    unittest.main()

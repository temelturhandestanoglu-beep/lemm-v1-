"""Tel merkezi ve yama için ham kayıt ve ara değer denetimleri."""
import importlib.util
import json
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location("wireprobe_private", Path(__file__).with_name("wireprobe26.py"))
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


class WireProbe26(unittest.TestCase):
    def test_layout(self):
        data = np.zeros((2, 12, w.ROWS, w.WIDTH, 3), np.uint8)
        raw = np.array([123.25, 1, -.5], "<f4")
        data[0, 5, 2, 120:124, :] = raw.view(np.uint8).reshape(3, 4).T
        self.assertEqual(w.decode(data.tobytes())[0, 5, 7, :3].tobytes(), raw.tobytes())
        with self.assertRaises(ValueError):
            w.sample(np.zeros(len(w.FIELD)))

    def test_signature(self):
        d = json.loads(w.PIN.read_text())
        self.assertEqual(w.P.digest(w.P.CAPTURE), w.P.CAPTURE_SHA)
        expected = json.loads(w.P.CAPTURE.read_text())
        self.assertEqual(d["device"], expected["device"])
        for key in ("wireprobe26.py", "blind26.py", "probe26.py"):
            self.assertEqual(w.P.digest(w.HERE/key), d["pins"][key])
        for name, case in d["cases"].items():
            self.assertEqual(case["equal_bytes"], 36*w.P.N)
            self.assertEqual(case["scene_sha256"], expected["files"][name]["cases"][w.CASES[name]]["echo"])
            for r in case["records"]:
                for m in ("V3", "echo"):
                    a, b = [np.asarray(step["rgb8"][m], dtype=np.int32) for step in r["steps"]]
                    self.assertEqual(((b[0]-b[1]-a[0]+a[1])**2).sum(), r["move"][m])

    def test_stage(self):
        for item in json.loads(w.PIN.read_text())["cases"].values():
            for row in item["records"]:
                for step in row["steps"]:
                    self.assertEqual(step["frame"], row["start"]+step["age"]-1)
                    self.assertEqual(step["delta255"], w.branch_values(step["event"], step["control"]))
                    for key in ("event", "control"):
                        d = step[key]
                        self.assertEqual(d["marker"], 123.25)
                        self.assertEqual(d["g_into"], d["input"] if d["slot"] else None)
                        self.assertEqual(d["g_shown"+str(d["slot"])], d["g_fresh"])
                        if d["corrected"]:
                            self.assertFalse(d["goT"])
                            self.assertEqual(d["v4_gap"], 0)
                            self.assertGreater(d["g_new"], 0)
                            expected = np.clip(np.array(d["wallQ"])+d["freshR"]+np.array(d["otherR"]), 0, 1)
                            np.testing.assert_allclose(d["o"], expected, atol=1e-7)
                            expected = np.clip(np.array(d["wallP"])+d["otherR" if d["slot"] else "freshR"], 0, 1)
                            np.testing.assert_allclose(d["first"], expected, atol=1e-7)
                        else:
                            self.assertEqual(d["o"], d["wallQ"])
                            self.assertEqual(d["first"], d["wallP"])
                        if d["open"] is not None:
                            base = np.array(d["g_fresh"])
                            own = base + d["open"]*d["pf"]*(np.array(d["wall_f"])-base)
                            measured = (1.-d["blend"])*own+d["blend"]*np.array(d["wall_own"])
                            np.testing.assert_allclose(d["shown"+str(d["slot"])], measured, atol=2e-7)


    def test_findings(self):
        doc = json.loads(w.PIN.read_text())
        base, alt = [doc["cases"][k] for k in ("base", "alt")]
        pts = lambda obj: [(item["x"], item["y"]) for item in obj["records"]]
        self.assertEqual(pts(base)[:3], w.MAIN)
        self.assertEqual(pts(alt)[:2], [(245, 83), (243, 83)])
        self.assertEqual(set(pts(alt)), {(x, y) for x in range(242, 247) for y in range(79, 84)})
        self.assertEqual([sum(item["move"][m] for item in alt["records"]) for m in ("V3", "echo")], [872, 1751])
        for obj, closer in ((base, [11, 6]), (alt, [0, 0])):
            self.assertEqual(obj["summary"], w.by_age(obj["records"]))
            self.assertEqual([s["closer"] for s in obj["summary"]], closer)
            for row in obj["records"]:
                for step in row["steps"]:
                    e, c = step["event"], step["control"]
                    self.assertEqual(step["diagnosis"], w.diagnostics(e, c))
                    self.assertFalse(e["goT"])
                    self.assertTrue(e["corrected"])
                    if step["age"] == 1:
                        self.assertEqual([e[k] for k in ("v4_valid", "confidence", "g_new")], [0, 0., 1.])
        self.assertAlmostEqual(base["summary"][0]["stats"]["q_wall_pair"]["mean"], 0.11282, places=5)
        self.assertAlmostEqual(alt["summary"][0]["stats"]["q_wall_pair"]["mean"], 30.22105, places=5)


if __name__ == "__main__":
    unittest.main()

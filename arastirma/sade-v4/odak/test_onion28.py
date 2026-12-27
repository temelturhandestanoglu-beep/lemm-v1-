"""Kanal farkı, yaş ve karışan kontrol örnekleri."""
import importlib.util
import json
from pathlib import Path
import unittest
import numpy as np

spec = importlib.util.spec_from_file_location("onion28_test_module", Path(__file__).with_name("onion28.py"))
o = importlib.util.module_from_spec(spec)
spec.loader.exec_module(o)


class Onion28(unittest.TestCase):
    def test_shared_motion(self):
        x = np.full((6, 1, 3), 100, np.uint8)
        rows = {k: np.stack([x, x]) for k in o.METHODS}
        rows["tenon"][:, 1:, 0, 0] = 97
        z = o.classify(x, rows)
        for k in ("tenon", "added", "own_only", "bare_exact", "clean_both", "added_bare_exact"):
            self.assertEqual(z[k][:, 0].tolist(), [True, False, False, False, False])
        self.assertFalse(z["residual_big"].any())

    def test_signed_return(self):
        x = np.full((6, 1, 3), 80, np.uint8)
        a = {k: np.stack([x, x]) for k in o.METHODS}
        a["tenon"][0, 1, 0] = [79, 81, 80]
        z = o.classify(x, a)
        self.assertTrue(o.early(z)["new_then_return"][0])
        self.assertEqual(int(z["residual_big"].sum()), 2)
        p = o.peak(np.array([[17, 9, 4]]), a, x, z["return"])
        self.assertEqual((p["age"], p["frame"], p["peak"]), (3, 6, 2))
        a["V3"][0, 1, 0] = [80, 80, 79]
        self.assertFalse(o.events(a["V3"], a["tenon"]).any())

    def test_wrong_direction(self):
        u = np.full((6, 1, 3), 20, np.uint8)
        a = {k: np.stack([u, u]) for k in o.METHODS}
        u[1:, 0, 1] += 3
        a["tenon"][1, 1:, 0, 0] -= 2
        a["tenon"][0, 1:, 0, 0] += 2
        z = o.classify(u, a)
        self.assertTrue(z["opposes_input"][0, 0] and z["opposes_large_bare"][0, 0])

    def test_evidence(self):
        doc = json.loads((o.E/"onion28.json").read_text())
        self.assertEqual(doc["pins"], o.PINS)
        for f, h in doc["source"].items():
            self.assertEqual(h, o.digest(o.D/f))
        for family, result in doc["results"].items():
            summary = result["summary"]
            labels = o.JOBS[family][-1]
            self.assertEqual(summary["all"], o.total([summary[x] for x in labels]))
            self.assertEqual(summary["all"], o.total(list(result["surface"].values())))
            self.assertEqual(summary["all"], o.total([row["scores"]["all"] for row in result["cases"].values()]))
            self.assertEqual(sum(summary["all"]["added"]), sum(len(r["added_cases"]) for r in result["cases"].values()))
            for group, row in summary.items():
                e = result["early"][group]
                self.assertEqual(row["tenon"][0], e["only_first"]+e["both"])
                self.assertEqual(row["tenon"][1], e["only_second"]+e["both"])
                for keys in (("both", "own_only", "filament_only", "neither"),
                             ("onset", "return", "clean_both", "off_both"), ("same_filament", "added"),
                             ("same_rivet", "vs_rivet_added")):
                    self.assertEqual(np.sum([row[k] for k in keys], axis=0).tolist(), row["tenon"])
        self.assertEqual(doc["results"]["lantern"]["summary"]["all"]["tenon"], [1018, 308, 276, 170, 174])
        self.assertEqual(doc["results"]["fringe"]["summary"]["all"]["tenon"], [1995, 905, 22, 4, 4])


if __name__ == "__main__":
    unittest.main()

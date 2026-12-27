"""Yalnız sentetik örnekler ve sabit kanıt. Vulkan ve model yüklenmez."""
import importlib.util
import json
from pathlib import Path
import unittest
import numpy as np

spec = importlib.util.spec_from_file_location("clean27_local", Path(__file__).with_name("clean27.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class Clean27(unittest.TestCase):
    def test_positions(self):
        xyz = np.array([[4, 6, 1], [5, 6, 1], [6, 6, 2], [4, 7, 1], [5, 7, 3]])
        self.assertEqual([v.tolist() for v in c.neighbours(xyz, "x")], [[0], [1]])
        self.assertEqual([v.tolist() for v in c.neighbours(xyz, "y")], [[0], [3]])
        with self.assertRaises(ValueError):
            c.neighbours(xyz[::-1], "x")
        self.assertEqual(c.where(xyz, 4, 2), dict(x=5, y=7, start=3, age=3, frame=5))

    def test_thresholds(self):
        a = np.zeros((2, 6, 1, 3), dtype=np.uint8)
        b = a.copy()
        b[0, :, 0] = [[4, 4, 4], [5, 5, 5], [5, 6, 5], [4, 7, 5], [4, 7, 5], [10, 7, 5]]
        d = c.steps(np.array([[7, 3, 4]]), {"V3": a, "echo": a, "b": b}, "b", True)
        self.assertEqual((d["v3"]["zero"], d["v3"]["one"], d["v3"]["over"]), (2, 1, 2))
        self.assertEqual(d["added"], 2)
        self.assertEqual(d["worst_added"], dict(x=7, y=3, start=4, frame=9, age=6, delta=6))

    def test_signed_edges(self):
        p = np.zeros((2, 6, 2, 3), dtype=np.uint8)
        p[0, 0, 0, 0] = p[1, 0, 1, 0] = 255
        p[0, 1, 1, 0] = 255
        p[1, 2, 1, 2] = 255
        e = c.edges(p, np.array([0]), np.array([1]))
        d = c.indicators(e)
        self.assertEqual(d["error"][0, 0], 510**2)
        self.assertEqual([int(d[k].sum()) for k in ("reversed", "new", "lost")], [1, 1, 1])

    def test_frozen(self):
        doc = json.loads((c.EV/"clean27.json").read_text())
        self.assertEqual(doc["selection"], c.digest(c.EV/"selection27.json"))
        self.assertEqual(doc["name"], json.loads((c.EV/"selection27.json").read_text())["name"])
        for path, h in doc["sources"].items():
            c.verify(c.D/path, h)
        for label, cases in doc["details"].items():
            self.assertEqual(doc["summary"][label], c.group_summary(cases.values()))
        combined = c.group_summary(r for section in doc["details"].values() for r in section.values())
        self.assertEqual(doc["summary"]["all"], combined)
        self.assertEqual(combined["n"], 286400+16*8486)
        for g in doc["summary"].values():
            for key in ("step", "colour"):
                z = g["steps"][key]
                for kind in ("v3", "echo", "echo_vs_v3"):
                    q = z[kind]
                    self.assertEqual(q["stable"], q["zero"]+q["one"]+q["over"])
                    self.assertEqual(5*g["n"], q["smaller"]+q["same"]+q["larger"])
                self.assertEqual(z["added"]-z["removed"], z["v3"]["over"]-z["echo_vs_v3"]["over"])
            for channel in ("rgb", "colour"):
                stats = g[channel]
                for method in c.REFS:
                    for k in ("reversed", "lost", "weaker", "new"):
                        d = stats["changes"][method][k]
                        self.assertEqual(d["added"]-d["removed"],
                                         stats["scores"][doc["name"]][k]-stats["scores"][method][k])
                        self.assertLessEqual(d["pairs_added"], d["added"])


if __name__ == "__main__":
    unittest.main()

"""Offline gate measurement invariants. Does not load captures, game or weights."""
import gzip
import json
import unittest
from pathlib import Path

from routepick import routes


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=Path(__file__).with_name("points.json.gz")
        with gzip.open(path) as f:
            cls.data=json.load(f)

    def test_no_excess(self):
        self.assertIsNone(routes.attribution(.1,.1,0.,.2)["film_fraction"])
        self.assertIsNone(routes.attribution(.1,.2,0.,.2)["direct_fraction"])
        self.assertAlmostEqual(routes.attribution(.2,.1,.3,.1)["film_fraction"],-1.)

    def test_scope(self):
        for bad in (("other","easy"),("g32","other")):
            with self.assertRaises(ValueError):
                routes.locate(*bad,{})
        self.assertEqual(self.data["manifest"],routes.PIN)
        self.assertFalse(self.data["acceptance"] or self.data["training"])
        self.assertTrue(self.data["offline"])

    def test_paired_coverage_and_endpoints(self):
        seen=set()
        self.assertEqual(set(self.data["groups"]),set(routes.SOURCES))
        for group in self.data["groups"].values():
            self.assertEqual(set(group["levels"]),set(routes.LEVELS))
            for level in group["levels"].values():
                frames=level["frames"]
                self.assertEqual(len(frames),3)
                self.assertEqual(len({f["tick"] for f in frames}),3)
                for frame in frames:
                    self.assertNotIn(frame["x"],seen)
                    seen.add(frame["x"])
                    values=frame["values"]
                    self.assertEqual(values["X"]["effect"],0.)
                    for name in routes.NAMES:
                        self.assertEqual(values[name+"_gate"],1.)
                        self.assertEqual(values[name],values[name+"_direct"])
                    for name in ("r27","r28","r29","r30"):
                        self.assertEqual(values[name],values["r17"])
                    self.assertEqual(values["r17_film"],values["r27_film"])
        self.assertEqual(len(seen),12)

    def test_attribution(self):
        for group in self.data["groups"].values():
            for k in routes.NAMES:
                v=group["mean"]
                frames=[f["values"] for l in group["levels"].values() for f in l["frames"]]
                for name in ("X","F","g32","s32",k,k+"_film",k+"_direct"):
                    self.assertAlmostEqual(v[name]["mae"],sum(f[name]["mae"] for f in frames)/6)
                a=group["attribution"][k]
                self.assertAlmostEqual(a["excess"],a["film_residual"]+a["vs_film"])
                self.assertAlmostEqual(a["vs_film"],v[k]["mae"]-v[k+"_film"]["mae"])
                self.assertAlmostEqual(a["film_fraction"]*a["excess"],a["vs_film"])
                self.assertEqual(a["vs_direct"],0.)
            self.assertEqual(routes.report(group["mean"]),group["attribution"])


if __name__=="__main__":
    unittest.main()

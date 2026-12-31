import unittest

from assess import fieldcheck as f


class Controls(unittest.TestCase):
    def test_baseline(self):
        d=f.reference()
        self.assertEqual(set(d["rows"]["srgb8"]),set(d["config"]["geometry"]))

    def test_improvement_and_single_family_loss(self):
        def measurement(v):
            return dict(n={"mae":140}, values={"mae":v})
        for n in (7,8,9):
            rows={str(i):dict(Y=measurement(.01),**{k:measurement(.014) for k in f.MANDATORY}) for i in range(n)}
            out=f.table(rows)
            self.assertEqual(bool(out["missing"]),n<8)
            self.assertEqual(out["failed"],[])
            if n>=8:
                rows["0"]["classic"]=measurement(.008)
                self.assertIn("classic",f.table(rows)["failed"])

    def test_gain_order(self):
        def v(a):
            return dict(n={"mae":84},values={"mae":a})
        rows={str(i):dict(Y=v(.002*i),**{k:v(.020) for k in f.MANDATORY}) for i in range(9)}
        record=f.table(rows)["gain"]["X"]["mae"]
        self.assertEqual(record["worst"],"8")
        self.assertAlmostEqual(record["worst3"][0][1],record["minimum"])

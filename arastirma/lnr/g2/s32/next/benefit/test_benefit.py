import unittest
import numpy as np
from . import measure as m,compare,base


class BenefitTests(unittest.TestCase):
    def test_ratio_of_averages(self):
        def row(v):
            return dict(values={"all":v},n={"all":100})
        rows={str(i):{"X":row(.2+i*.07),"S32":row(.1),"Y":row(.15+i*.07)} for i in range(8)}
        r=m.paired(rows,m.classify(rows,0.),"Y","all")
        self.assertAlmostEqual(r["K"],.05/(.1+3.5*.07))
        self.assertAlmostEqual(r["margin90"]["mean"],.05-.9*(.1+3.5*.07))
        self.assertAlmostEqual(r["margin100"]["mean"],-r["loss"]["mean"])
        self.assertFalse(r["passes90"])
        rows["4"]["Y"]["n"]["all"]=63
        z=m.paired(rows,m.classify(rows,0.),"Y","all")
        self.assertIsNone(z["K"])
        self.assertIsNone(z["loss"]["ci"])
        self.assertFalse(z["worst_safe"])

    def test_unreliable_and_unbounded(self):
        def row(v):
            return dict(values={"m":v},n={"m":64})
        rows={i:{"X":row(.31),"S32":row(.3),"Y":row(.2)} for i in range(8)}
        self.assertAlmostEqual(m.paired(rows,m.classify(rows,0.),"Y","m")["K"],11.)
        self.assertIsNone(m.paired(rows,m.classify(rows,.02),"Y","m")["K"])
        for v in rows.values():
            v["S32"]=row(.37)
        self.assertIsNone(m.paired(rows,m.classify(rows,0.),"Y","m")["K"])

    def test_direction(self):
        x=np.array([[.2,.1,.4],[.4,.01,0.]])
        mask=np.array([True,True])
        r=m.direction(2*x,x,mask)
        self.assertEqual(r["gain"],2.)
        self.assertEqual(r["energy"],4.)
        self.assertLessEqual(r["orthogonal"],np.spacing(1.))
        self.assertIsNone(m.direction(0*x,x,mask)["cosine"])
        self.assertIsNone(m.direction(x,0*x,mask)["gain"])

    def test_encoding_and_match_bounds(self):
        self.assertAlmostEqual(compare.align(.4,.14),.35)
        self.assertEqual(compare.align(.4,.8),1.)
        self.assertEqual(compare.align(.4,-.4),0.)
        self.assertIsNone(compare.align(0.,.3))
        x=np.full((1,8,8,3),.17,dtype="f")
        y=.8*x
        for mode in m.MODES:
            np.testing.assert_array_equal(base.mix(x,y,0.,mode),m.code(x,mode))
            np.testing.assert_array_equal(base.mix(x,y,1.,mode),m.code(y,mode))
        with self.assertRaises(ValueError):
            base.legacy("field")

    def test_archived_values(self):
        from pathlib import Path
        d=base.load(Path(__file__).parent/"pilot.json.gz")
        r=d["sets"]["ray2_fp32"]
        self.assertAlmostEqual(r["summary"]["X"]["values"]["all"]["mean"],.0501716,places=7)
        self.assertAlmostEqual(r["summary"]["S32"]["values"]["all"]["mean"],.03392914,places=7)
        self.assertAlmostEqual(r["paired"]["G32"]["all"]["K"],.038640,places=6)
        self.assertAlmostEqual(r["summary"]["S32"]["values"]["ghost1"]["mean"],.00924,places=5)
        self.assertIsNone(d["sets"]["light32_fp32"]["paired"]["Y"]["all"]["K"])

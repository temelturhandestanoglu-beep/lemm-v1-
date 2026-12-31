import unittest
import numpy as np
from field import probe as p,stage,audit


class FieldTests(unittest.TestCase):
    def test_disjoint_recipes_and_bad_inputs(self):
        # The design is checked here without rendering the reserved split.
        names=[a for group in p.FAMILIES.values() for a in group]
        self.assertEqual(len(names),24)
        self.assertEqual(len(set(names)),24)
        for bad in (-1,8,True,3.2):
            with self.assertRaises(ValueError):
                p.pair("dev",bad,"cue")
        with self.assertRaises(ValueError):
            p.pair("dev",0,"bad")

    def test_every_local_pair(self):
        for split in ("train","dev"):
            for i in range(8):
                for kind in p.KINDS:
                    d=p.pair(split,i,kind)
                    x,t,m=d["x"],d["t"],d["mask"]
                    self.assertEqual(x.shape,(2,88,88,3))
                    self.assertEqual(x.dtype,np.float32)
                    self.assertEqual(t.dtype,np.float32)
                    self.assertEqual(m.dtype,np.bool_)
                    self.assertTrue(np.isfinite(t).all() and t.min()>=0 and t.max()<=1)
                    self.assertTrue(np.array_equal(x[0,30:58,30:58],x[1,30:58,30:58]))
                    self.assertEqual(np.array_equal(*x),kind=="hidden")
                    self.assertTrue(np.array_equal(*d["mat"]))
                    self.assertEqual(np.array_equal(*t[:,m]),kind=="decoy")
                    for k in range(1,7):
                        self.assertEqual((d["mat"][0,m]==k).sum(),96)
                    if kind!="hidden":
                        delta=(x[0]!=x[1]).any(-1)
                        nearby=np.lib.stride_tricks.sliding_window_view(delta,(35,35)).any((-2,-1))
                        self.assertTrue(nearby[15:39,15:39].all())
                    else:
                        self.assertTrue((np.linalg.norm(t[0,m]-t[1,m],axis=-1)>0).any())

    def test_neutral_pair(self):
        a,b=stage.neutral(False),stage.neutral(True)
        self.assertTrue(np.array_equal(a["x"],a["t"]))
        self.assertTrue(np.array_equal(a["x"][30:58,30:58],b["x"][30:58,30:58]))
        self.assertGreaterEqual((b["shadow"]&p.MASK).sum(),64)
        self.assertEqual(np.ptp(b["t"],axis=-1).max(),0)

    def test_closed_form_radiosity(self):
        spec=p.recipe("dev",0)
        source=stage.walls(spec,False)
        wall=stage.walls(spec,True)
        self.assertTrue((wall>source).all())
        a=spec["phase"]
        rho=np.array([[.75,.42+.17*np.cos(a),.29],[.28,.52,.76]])
        f=(108*48)/(np.pi*184**2)
        np.testing.assert_allclose(wall,source+rho*f*wall[::-1],rtol=1e-12)

    def test_physical_interventions(self):
        v=stage.frame("dev",0,0)
        a=stage.frame("dev",0,0,())
        self.assertTrue(np.array_equal(a["t"],v["x"]))
        self.assertGreaterEqual(v["contact"].sum(),64)
        for k in stage.SWITCHES:
            b=stage.frame("dev",0,0,set(stage.SWITCHES)-{k})
            self.assertTrue(np.array_equal(v["x"],b["x"]))
            self.assertGreaterEqual((abs(v["t"]-b["t"]).max(-1)>1e-6).sum(),64)
        self.assertTrue(np.array_equal(v["t"][~v["changed"]],v["t0"][~v["changed"]]))

    def test_temporal_truth_and_cut(self):
        import measure2
        d=stage.sequence("dev",2)
        self.assertFalse(d["age"][-1].any())
        self.assertTrue((d["age"]>=7).any())
        self.assertTrue(d["occluded"].any())
        self.assertTrue((d["changed"]&~d["obj"]).any())
        row=measure2.score(d,d["t"],d["t0"])
        for group in ("ghost1","reverse2","surface_jump23","flicker","mae"):
            self.assertGreaterEqual(row[group+"_n"],64)
            self.assertLessEqual(row[group],1e-6)

    def test_native_grid(self):
        for width in (1920,2560):
            a=next(stage.native("dev",0,width,1))[1]
            b=next(stage.native("dev",0,width,2))[1]
            self.assertEqual(a["x"].shape,(1,width,3))
            self.assertTrue(np.array_equal(a["t"],b["t"][:1]))
        with self.assertRaises(ValueError):
            next(stage.native("dev",0,320))

    def test_null_denominators(self):
        a=np.ones((8,8,3))*.03
        m=np.ones((8,8),bool)
        r=audit.difference(a,a*0,m)
        self.assertIsNone(r["gain"])
        self.assertIsNone(r["cosine"])
        self.assertEqual(r["false_response"],1.)
        self.assertEqual(audit.difference(-a,a,m)["wrong"],1.)
        self.assertEqual(audit.difference(a*0,a,m)["missed"],1.)
        self.assertIsNone(audit.stats([0.]*7)["ci"])
        self.assertEqual(audit.stats([0.]*8)["ci"],[0.,0.])

    def test_missing_highlight_is_not_zero_error(self):
        from field.detail import highlight
        q=np.zeros((20,20))
        t=q.copy()
        t[7:12,7:12]=1.
        m=np.ones_like(t,bool)
        a=highlight(m,q,t)
        self.assertTrue(a["missing"])
        self.assertIsNone(a["width"])
        b=highlight(m,t,t)
        self.assertEqual(b["position"],0.)
        self.assertEqual(b["width"],0.)

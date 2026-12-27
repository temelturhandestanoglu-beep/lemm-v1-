"""Prism input tests. No model, output target or score."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

G = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("prism_scene.py"))))
PIN = "389808f58fadaf5e6f1abc63831c900986dc8e5309d189eb71392d4e1253b09e"


class Prism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,hz):G.layers(w,h,hz) for w,h in G.SIZES for hz in G.RATES}

    def test_lock(self):
        doc = G.check()
        self.assertEqual((doc["sha256"],G.PIN),(PIN,PIN))
        self.assertEqual((doc["cases"],doc["frames"],doc["pixels"]),(32,768,520704))
        self.assertEqual(G.STREAMS,("event","wall","dark","blank"))
        self.assertEqual((G.GUIDES,G.PHASES,G.NETWORKS),(("exact","broken"),(0,1),("wide","fine")))
        self.assertEqual((G.MARGIN,G.WARM,G.PATCH,G.SAMPLES),(5,4,5,4))
        self.assertEqual([doc["counts"][k] for k in ("all","reveal","open0","reopen0","flat_trail",
                         "full_wrong","full_wrong_wall","final")],[161920,5144,4000,216,4616,31472,23352,32384])
        self.assertEqual([doc["by_guide"][k]["full_entirely_other"] for k in G.GUIDES],[96,144])
        with self.assertRaises(ValueError):
            G.inputs(28,21,35)

    def test_factorial(self):
        for shape,data in self.data.items():
            im,m,z,_,d = data
            x,v,c = G.inputs(*shape)
            self.assertEqual(tuple(x),G.STREAMS)
            self.assertEqual(tuple(v),G.STREAMS)
            self.assertEqual(set(np.unique(c)),set(G.LEVELS))
            np.testing.assert_array_equal(c,d["trust"])
            for k,a in G.arrays((data,x,v,c)):
                self.assertFalse(a.flags.writeable,k)
                self.assertTrue(np.isfinite(a).all(),k)
            for k in im:
                self.assertTrue(0.<im[k].min()<im[k].max()<1.)
                self.assertEqual(x[k].shape,(*c.shape,3))
                np.testing.assert_array_equal(x[k],im[k])
                np.testing.assert_array_equal(x[k][:3],x[k][1:4])
                for guide in G.GUIDES:
                    np.testing.assert_array_equal(v[k][guide],m[k][guide])
            for a,b in (("event","wall"),("dark","blank")):
                np.testing.assert_array_equal(x[a][z["clear"]],x[b][z["clear"]])
            for a,b in (("event","dark"),("wall","blank")):
                np.testing.assert_array_equal(x[a][~d["lamp"]],x[b][~d["lamp"]])
                for guide in G.GUIDES:
                    np.testing.assert_array_equal(v[a][guide],v[b][guide])
            light = x["wall"]-x["blank"]
            np.testing.assert_allclose(x["event"]-x["dark"],(1.-d["cover"][...,None])*light,
                                       rtol=0.,atol=2.e-16)
            self.assertTrue((light[d["lamp"]]>0.).all())
            np.testing.assert_array_equal(d["body"]+d["fine"],d["cover"])

    def test_timing(self):
        for (w,h,hz),(im,m,z,_,d) in self.data.items():
            n = hz//12
            def frames(k):
                return np.flatnonzero(z[k].any((1,2))).tolist()
            self.assertEqual(frames("rise"),[3+3*n])
            self.assertEqual(frames("fall"),[4+5*n])
            self.assertEqual(frames("halt"),[4+5*n+(-1 if w==28 else 1)])
            self.assertEqual(frames("last"),[3+8*n])
            self.assertTrue(z["shadow"][frames("halt")].any())
            self.assertFalse((z["flat"]&z["shadow"]).any())
            self.assertFalse((z["lit"]&z["after"]).any())
            self.assertTrue((d["trust"][z["final"]]==1.).all())
            for k,a in im.items():
                np.testing.assert_array_equal(a[z["final"]],np.roll(a,1,axis=0)[z["final"]])
                for v in m[k].values():
                    self.assertFalse(v[z["final"]].any())
            for j in range(3):
                for k in ("rise","fall"):
                    self.assertEqual(frames(k+str(j)),[frames(k)[0]+j])

    def test_openings(self):
        for im,_,z,_,d in self.data.values():
            old = np.roll(d["cover"],1,axis=0)
            np.testing.assert_array_equal(z["reveal"],z["clear"]&(old>0.))
            np.testing.assert_array_equal(z["hide"],z["covered"]&(old==0.))
            for prefix in ("open","reopen"):
                t,b,a = np.where(z[prefix+"0"])
                self.assertTrue(z["reveal"][t,b,a].all())
                for j in range(3):
                    mask = z[prefix+str(j)]
                    self.assertTrue(z["clear"][t+j,b,a].all())
                    self.assertTrue(mask[t+j,b,a].all() and int(mask.sum())==len(t))
                    if prefix=="reopen":
                        self.assertTrue(z["rise"+str(j)][mask].all())
                        np.testing.assert_allclose(im["event"][mask]*255.-[111,73,49],0.,atol=1.e-12)
                        np.testing.assert_allclose(im["dark"][mask]*255.-[19,24,32],0.,atol=1.e-12)
            t,b,a = np.where(z["flat_trail"])
            self.assertTrue((d["cover"][t[:,None]-[1,2,3],b[:,None],a[:,None]]>0.).any(1).all())
            self.assertFalse(z["near"][t,b,a].any())

    def test_reprojection(self):
        for _,m,z,by,d in self.data.values():
            t,y,x = np.where(z["clear"])
            wrong = (m["event"]["exact"]!=m["event"]["broken"]).any(-1)
            np.testing.assert_array_equal(z["full_wrong"],wrong&z["full"])
            np.testing.assert_array_equal(z["full_wrong_wall"],wrong&z["full"]&z["clear"])
            self.assertFalse(m["event"]["exact"][z["clear"]].any())
            k,b,a = np.where(z["all"]&(d["cover"]>=.5))
            np.testing.assert_array_equal(m["event"]["exact"][k,b,a],d["pos"][k-1]-d["pos"][k])
            for key,v in m["event"].items():
                self.assertTrue((abs(v)<G.MARGIN).all())
                u,r = (np.column_stack((x,y))+v[t,y,x]).T
                a,b = u.astype(int),r.astype(int)
                hits = np.zeros(len(t))
                for j,wy in enumerate((1.-(r-b),r-b)):
                    for i,wx in enumerate((1.-(u-a),u-a)):
                        hits += wx*wy*d["cover"][t-1,b+j,a+i]
                np.testing.assert_array_equal(hits>0.,by[key]["other"][t,y,x])
                np.testing.assert_array_equal(hits==1.,by[key]["entirely_other"][t,y,x])
                np.testing.assert_array_equal(by[key]["full_entirely_other"],
                                              by[key]["entirely_other"]&z["full"])
            np.testing.assert_array_equal(by["exact"]["other"],z["reveal"])

    def test_coverage(self):
        for _,_,z,b,_ in self.data.values():
            for table in (z,*b.values()):
                for k,mask in table.items():
                    self.assertTrue((mask<=z["all"]).all() and mask[:,7:-7,7:-7].any(),k)
            np.testing.assert_array_equal(z["clear"]|z["covered"],z["all"])
            np.testing.assert_array_equal(z["missing"]|z["partial"]|z["full"],z["all"])


if __name__=="__main__":
    unittest.main()

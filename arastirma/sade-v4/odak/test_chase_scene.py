"""Chase source checks. Reconstruct the geometry without using a picture model."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

g = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("chase_scene.py").resolve())))
PIN = "e8d497800fbb0780184a2a282d8cfdba34d5784b8ed5d5f30fd1b44f5e2ef4bb"


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,f):g.layers(w,h,f) for w,h in g.SIZES for f in g.RATES}

    def test_pinned(self):
        rec = g.check()
        self.assertEqual(rec["sha256"],PIN)
        self.assertEqual(g.PIN,PIN)
        self.assertEqual((rec["cases"],rec["frames"],rec["pixels"]),(32,1152,1382400))
        self.assertEqual(g.LEVELS,(0.,.25,.5,.75,1.))
        self.assertEqual(g.NETWORKS,("wide","fine"))
        self.assertEqual(g.PHASES,(0,1))
        self.assertEqual(rec["trust"]["event"],[153324,63496,28912,60404,308264])
        self.assertEqual(rec["trust"]["wall"],[146836,75800,31904,70320,289540])
        self.assertEqual([rec["counts"][k] for k in ("all","reveal","lit_reveal","open0","final")],
                         [614400,15192,3320,12576,134400])
        with self.assertRaises(ValueError):
            g.layers(36,24,48)

    def test_input_pair(self):
        for (w,h,hz),(im,guides,z,d) in self.data.items():
            self.assertEqual(tuple(im),("event","wall"))
            self.assertEqual(tuple(guides),tuple(im))
            for _,arr in g.arrays((im,guides,z,d)):
                self.assertFalse(arr.flags.writeable)
            for v in im.values():
                self.assertEqual(v.shape,(4+hz*2//3,h,w,3))
                self.assertTrue(0 < v.min() and v.max() < 1.)
                np.testing.assert_array_equal(v[z["final"]],np.roll(v,1,axis=0)[z["final"]])
            a,b = im.values()
            np.testing.assert_array_equal(a[:4],b[:4])
            np.testing.assert_array_equal(a[~d["solid"]],b[~d["solid"]])
            panel = d["panel"]+d["illumination"]
            panel[d["shadow"]] *= .1875
            np.testing.assert_array_equal(b,panel/255.)
            self.assertTrue(z["rise"].any() and z["fall"].any())
            self.assertFalse((z["rise"] & z["fall"]).any())
            self.assertFalse((z["shadow"] & z["sun"]).any())
            self.assertTrue((z["shadow"] & z["reveal"]).any())
            self.assertTrue((z["sun"] & z["reveal"]).any())
            self.assertTrue((z["track"] & z["reveal"]).any())
            self.assertTrue((z["outage"] & z["border"]).any())

    def test_world(self):
        for im,gs,z,d in self.data.values():
            t,y,x = np.where(z["all"])
            xy = np.column_stack((x,y))
            p = xy+d["camera"][t]
            previous = p-d["camera"][t-1]
            inside = d["solid"][t,y,x]
            through = d["solid"][t-1,previous[:,1],previous[:,0]]
            np.testing.assert_array_equal(z["reveal"][t,y,x],~inside & through)
            for tag in im:
                r = previous.copy()
                if tag == "event":
                    k = t[inside]
                    r[inside] -= d["slide"][k]-d["slide"][k-1]
                    np.testing.assert_array_equal(im[tag][k,y[inside],x[inside]],
                                                  im[tag][k-1,r[inside,1],r[inside,0]])
                np.testing.assert_array_equal(gs[tag]["exact"]["mv"][t,y,x],r-xy)
                self.assertLessEqual(abs(r-xy).max(),3)
            self.assertTrue(np.all(gs["event"]["exact"]["trust"][z["reveal"]] == 0.))
            self.assertTrue(np.any(gs["event"]["late"]["trust"][z["reveal"]] > 0.))
            self.assertTrue((z["lit_reveal"] <= z["reveal"]).all())
            self.assertFalse((~z["reveal"] & z["open0"]).any())
            t,y,x = np.where(z["open0"])
            p = np.column_stack((x,y))+d["camera"][t]
            for j in range(3):
                a,b = (p-d["camera"][t+j]).T
                mark = z["open"+str(j)]
                self.assertEqual(mark.sum(),len(t))
                self.assertTrue((mark <= z["clear"]).all())
                self.assertTrue(mark[t+j,b,a].all())

    def test_masks(self):
        for (w,h,_),(_,_,z,d) in self.data.items():
            expected = np.zeros_like(d["solid"])
            expected[4:,5:-5,5:-5] = True
            np.testing.assert_array_equal(z["all"],expected)
            np.testing.assert_array_equal(z["clear"]|z["covered"],expected)
            for mask in z.values():
                self.assertTrue((mask <= expected).all())
                self.assertTrue(mask[:,7:-7,7:-7].any())
            self.assertEqual(z["last"].sum(),(w-10)*(h-10))

    def test_reliability(self):
        for im,gs,z,d in self.data.values():
            t,y,x = np.where(z["all"])
            for key,image in im.items():
                material = d["solid"] if key == "event" else np.zeros_like(d["solid"])
                for tag,m in gs[key].items():
                    trust = m["trust"]
                    self.assertTrue(np.all(trust[z["outage"]] == 0.))
                    self.assertTrue(np.all(trust[z["final"]] == 1.))
                    self.assertTrue(np.all(trust[:4] == 1.))
                    dx,dy = m["mv"][t,y,x].T
                    u,v = x+dx,y+dy
                    same = material[t,y,x] == material[t-1,v,u]
                    e = abs(image[t,y,x]-image[t-1,v,u]).max(-1)*255.
                    support = np.minimum(d["support"][t,y,x],sum(e<k-1.e-9 for k in (6,18,42,80)))
                    np.testing.assert_array_equal(trust[t,y,x],np.where(same,support*.25,0.))
                    for slot in (0,1):
                        self.assertEqual(set(trust[t[slot==t%2],y[slot==t%2],x[slot==t%2]]),set(g.LEVELS))
                    if tag == "late":
                        self.assertTrue((m["mv"] != gs[key]["exact"]["mv"]).any())


if __name__ == "__main__":
    unittest.main()

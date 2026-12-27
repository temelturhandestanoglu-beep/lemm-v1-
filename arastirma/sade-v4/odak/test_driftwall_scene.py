"""Geometry, rotation, visibility and bilinear surface labels only."""
from pathlib import Path
from types import SimpleNamespace
import runpy
import unittest
import numpy as np

g = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().with_name("driftwall_scene.py"))))
PIN = "f0ef11d221608f3a3ce5c2522361ae9ddd3bcd17e26dccd9756bf3f8dd827b80"


class DriftwallScene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,r):g.layers(w,h,r) for w,h in g.SIZES for r in g.RATES}

    def test_pinned(self):
        rec = g.check()
        self.assertEqual((g.PIN,rec["sha256"]),(PIN,PIN))
        self.assertEqual((rec["cases"],rec["frames"],rec["pixels"]),(32,1008,1118880))
        self.assertEqual(g.PHASES,(0,1))
        self.assertEqual(g.NETWORKS,("wide","fine"))
        self.assertEqual(g.LEVELS,(0.,.125,.375,.625,.875,1.))
        self.assertEqual([rec["counts"][k] for k in ("all","wire","reveal","partial","late_only")],
                         [479600,41600,17424,203168,19712])
        self.assertEqual([rec["by_guide"][v]["wrong"] for v in ("exact","late")],[23292,28732])
        with self.assertRaises(ValueError):
            g.layers(32,24,64)

    def test_inputs_and_halt(self):
        for (w,h,r),(im,gs,z,m,d) in self.data.items():
            self.assertEqual(tuple(im),("event","wall"))
            for _,a in g.arrays((im,gs,z,m,d)):
                self.assertFalse(a.flags.writeable)
                self.assertTrue(np.isfinite(a).all())
            for image in im.values():
                self.assertEqual(image.shape,(4+5*r//8,h,w,3))
                self.assertTrue(image.min()>0. and image.max()<1.)
                np.testing.assert_array_equal(image[1:4],image[:3])
                np.testing.assert_array_equal(image[z["halt"]|z["final"]],
                                              np.roll(image,1,axis=0)[z["halt"]|z["final"]])
            np.testing.assert_array_equal(im["event"][z["clear"]],im["wall"][z["clear"]])
            np.testing.assert_array_equal(d["wheel"],d["wires"]|d["hub"]|d["ring"])
            self.assertFalse((d["wires"] & (d["hub"]|d["ring"])).any())
            self.assertFalse((z["shadow"] & z["sun"]).any())
            self.assertTrue(z["shadow_reveal"].any())
            for pair in gs.values():
                exact,late = pair.values()
                np.testing.assert_array_equal(exact[:-1],late[1:])
                self.assertTrue(abs(exact).max()<3.)
                self.assertTrue((exact[z["halt"]] == 0.).all())
                self.assertTrue(abs(late[z["halt"]]).max()>=1.)
                self.assertFalse(late[z["final"]].any())
            np.testing.assert_array_equal(np.diff(d["camera"],axis=0)[2+3*r//8],[1,1])

    def test_projection(self):
        # Independent inverse mapping through each pixel's rotating local coordinate.
        for (w,h,r),(_,gs,z,_,d) in self.data.items():
            t,y,x = np.where(z["all"])
            scale = w/32.
            xy = np.column_stack((x,y))
            p = xy+d["camera"][t]
            prev = p-d["camera"][t-1]
            np.testing.assert_array_equal(gs["wall"]["exact"][t,y,x],prev-xy)
            now = d["wheel"][t,y,x]
            past = d["wheel"][t-1,prev[:,1],prev[:,0]]
            np.testing.assert_array_equal(z["reveal"][t,y,x],past & ~now)
            origin = scale*(18.75+13.25j)-(.5+.5j)
            world = p[:,0]+1j*p[:,1]-origin
            true = np.where(now,world*np.exp(1j*(d["angle"][t-1]-d["angle"][t])),world)
            mv = gs["event"]["exact"][t,y,x]
            got = xy+mv+d["camera"][t-1]
            np.testing.assert_allclose(got[:,0]+1j*got[:,1]-origin,true,rtol=0.,atol=2.e-14)
            t,y,x = np.where(z["open0"])
            world = np.column_stack((x,y))+d["camera"][t]
            self.assertTrue(z["reveal"][t,y,x].all())
            for j in range(3):
                a,b = (world-d["camera"][t+j]).T
                mask = z["open"+str(j)]
                self.assertEqual(mask.sum(),len(t))
                self.assertTrue(mask[t+j,b,a].all() and (mask<=z["clear"]).all())

    def test_surface_mass(self):
        for im,gs,z,m,d in self.data.values():
            t,y,x = np.where(z["all"])
            for tag,motion in gs["event"].items():
                # Sample the previous ID field, then use 1-alpha on the foreground.
                u,v = (np.column_stack((x,y))+motion[t,y,x]).T
                a,b = np.floor(u).astype(int),np.floor(v).astype(int)
                def lerp(first,last,f):
                    return (1.-f)*first+f*last
                ident = d["wheel"]
                def line(j):
                    return lerp(ident[t-1,j,a],ident[t-1,j,a+1],u-a)
                alpha = lerp(line(b),line(b+1),v-b)
                expected = np.where(ident[t,y,x],1.-alpha,alpha)
                np.testing.assert_allclose(d["wrong_mass"][tag][t,y,x],expected,atol=5.e-16,rtol=0.)
                r = m[tag]
                np.testing.assert_array_equal(r["wrong"][t,y,x],z["partial"][t,y,x]&(expected>1.e-10))
                np.testing.assert_array_equal(r["same"]|r["wrong"],z["partial"])
                np.testing.assert_array_equal(r["wrong_all"]|r["wrong_some"],r["wrong"])
                np.testing.assert_array_equal(r["wrong_wall"]|r["wrong_wheel"],r["wrong"])
            np.testing.assert_array_equal(m["exact"]["wrong_wall"],z["mixed_reveal"])
            np.testing.assert_array_equal(z["late_only"],m["late"]["wrong"] & m["exact"]["same"])
            self.assertFalse((z["both_bad"] & z["late_only"]).any())

    def test_coverage(self):
        for (_,_,r),(im,gs,z,m,d) in self.data.items():
            c = d["trust"]
            core = np.zeros_like(c,dtype=bool)
            core[4:,5:-5,5:-5] = True
            np.testing.assert_array_equal(z["all"],core)
            self.assertTrue((c[:4] == 1.).all() and (c[z["final"]] == 1.).all())
            t,y,x = np.where(core & ~z["final"])
            phase = (x//3+3*(y//2)+5*(t-4))%6
            np.testing.assert_array_equal(c[t,y,x],np.asarray(g.LEVELS)[phase])
            for slot in (0,1):
                sub = t%2 == slot
                self.assertEqual(set(c[t[sub],y[sub],x[sub]]),set(g.LEVELS))
            for group in [z,*m.values()]:
                for mask in group.values():
                    self.assertTrue((mask<=core).all() and mask[:,7:-7,7:-7].any())


if __name__ == "__main__":
    unittest.main()

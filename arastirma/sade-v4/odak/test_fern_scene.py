"""Independent checks on source frames, visibility and labels only."""
from pathlib import Path
from types import SimpleNamespace
import runpy
import unittest
import numpy as np

g = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().with_name("fern_scene.py"))))
PIN = "7cf56db5a5609208daf25056332454c647e930151ac13cbf7a1b5983f4839560"


class Fern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes = {(w,h,r):g.layers(w,h,r) for w,h in g.SIZES for r in g.RATES}

    def test_content(self):
        rec = g.check()
        self.assertEqual(g.PIN,PIN)
        self.assertEqual(rec["sha256"],PIN)
        self.assertEqual((rec["cases"],rec["frames"],rec["pixels"]),(32,896,960960))
        self.assertEqual(g.NETWORKS,("wide","fine"))
        self.assertEqual(g.PHASES,(0,1))
        self.assertEqual(g.LEVELS,(0.,.25,.75,1.))
        self.assertEqual([rec["counts"][k] for k in ("all","alias","illumination","reveal","open0")],
                         [401280,12392,29288,33480,15320])
        self.assertEqual([rec["by_guide"][k]["other_equal"] for k in g.GUIDES],[6196,14732])
        with self.assertRaises(ValueError):
            g.inputs(45,33,60)

    def test_input_boundary(self):
        for shape,(im,m,z,b,d) in self.scenes.items():
            rgb,flow,trust = g.inputs(*shape)
            self.assertEqual(tuple(rgb),("event","wall"))
            self.assertEqual(tuple(flow),tuple(rgb))
            np.testing.assert_array_equal(trust,d["trust"])
            for name,a in rgb.items():
                self.assertEqual(tuple(flow[name]),("exact","broken"))
                self.assertTrue(a.min()>0. and a.max()<1.)
                np.testing.assert_array_equal(a,im[name])
                np.testing.assert_array_equal(a[:3],a[1:4])
                np.testing.assert_allclose(a*255.,np.rint(a*255.),rtol=0.,atol=1.e-12)
                for key,v in flow[name].items():
                    np.testing.assert_array_equal(v,m[name][key])
            for _,a in g.arrays((im,m,z,b,d,rgb,flow,trust)):
                self.assertTrue(np.isfinite(a).all())
                self.assertFalse(a.flags.writeable)
            np.testing.assert_array_equal(im["event"][z["clear"]],im["wall"][z["clear"]])
            np.testing.assert_array_equal(im["wall"],(d["stone"]+d["light"])/255.)
            self.assertTrue((im["wall"]*255.<82.).all())
            self.assertEqual(set(d["owner"].ravel()),{0,1,2})
            self.assertTrue((d["owner"][d["overlap"]]==2).all())

    def test_vector_mapping(self):
        for (w,h,r),(im,m,z,b,d) in self.scenes.items():
            t,y,x = np.where(z["all"])
            xy = np.column_stack((x,y))
            camera = d["camera"]
            for stream in im:
                owner = d["owner"] if stream=="event" else np.zeros_like(d["owner"])
                exact = m[stream]["exact"]
                self.assertLessEqual(abs(exact).max(),3)
                pos = xy+camera[t]
                prev = pos-camera[t-1]
                for k,key in enumerate(("rear","front"),start=1):
                    active = owner[t,y,x]==k
                    q = t[active]
                    prev[active] += d[key][q-1]-d[key][q]
                np.testing.assert_array_equal(exact[t,y,x],prev-xy)
                late = exact[t-1,y,x].copy()
                late[(x//4+2*(y//3)+3*t)%7==2] = 0
                np.testing.assert_array_equal(m[stream]["broken"][t,y,x],late)
                self.assertTrue(np.any(late!=exact[t,y,x]))
            self.assertFalse(m["wall"]["exact"][z["pan_stop"]].any())
            self.assertTrue(m["event"]["exact"][z["pan_stop"]].any())
            self.assertFalse(m["event"]["exact"][z["halt"]].any())
            self.assertTrue(m["event"]["broken"][z["halt"]].any())
            self.assertFalse(m["event"]["broken"][z["final"]].any())
            self.assertTrue((d["trust"][z["final"]]==1.).all())
            for key in im:
                np.testing.assert_array_equal(im[key][z["final"]|z["halt"]],
                                     np.roll(im[key],1,axis=0)[z["final"]|z["halt"]])

    def test_colour_and_id(self):
        for im,m,z,b,d in self.scenes.values():
            t,y,x = np.where(z["all"])
            ids,image = d["owner"],im["event"]
            for tag,mv in m["event"].items():
                u,v = (np.column_stack((x,y))+mv[t,y,x]).T
                same = ids[t,y,x]==ids[t-1,v,u]
                equal = np.max(abs(image[t,y,x]-image[t-1,v,u]),-1)==0.
                for label,mask in (("other_equal",~same&equal),("other_unequal",~same&~equal),
                                   ("same_equal",same&equal),("same_unequal",same&~equal)):
                    np.testing.assert_array_equal(mask,b[tag][label][t,y,x])
                if tag=="exact":
                    np.testing.assert_array_equal(z["alias"],b[tag]["other_equal"])
                    np.testing.assert_array_equal(z["illumination"],b[tag]["same_unequal"])
                    active = z["illumination"][t,y,x]
                    self.assertTrue((ids[t[active],y[active],x[active]]==0).all())
                    np.testing.assert_array_equal(d["stone"][t,y,x][active],d["stone"][t-1,v,u][active])
                    self.assertTrue((d["light"][t,y,x]!=d["light"][t-1,v,u]).any(-1)[active].all())
                    changes = np.zeros(len(t),bool)
                    for dx,dy in ((1,0),(0,-1),(-1,0),(0,1)):
                        changes |= (image[t,y+dy,x+dx]!=image[t-1,v+dy,u+dx]).any(-1)
                    np.testing.assert_array_equal(changes&~same&equal,z["alias_neighbours"][t,y,x])
            self.assertFalse((z["alias"]&z["illumination"]).any())
            self.assertTrue((z["alias"]&~z["alias_neighbours"]).any())
            # The front layer always reprojects to itself. A colour alias can
            # expose either the rear leaf or the wall, never the front leaf.
            self.assertEqual(set(ids[z["alias"]]),{0,1})
            self.assertTrue((image[z["alias"]]==np.array([18,23,25])/255.).all())

    def test_openings(self):
        for im,m,z,b,d in self.scenes.values():
            t,y,x = np.where(z["all"])
            pos = np.column_stack((x,y))+d["camera"][t]
            u,v = (pos-d["camera"][t-1]).T
            old = d["owner"][t-1,v,u]
            np.testing.assert_array_equal(z["reveal"][t,y,x],(old!=0)&(d["owner"][t,y,x]==0))
            np.testing.assert_array_equal(z["hide"][t,y,x],(old==0)&(d["owner"][t,y,x]!=0))
            t,y,x = np.where(z["reveal"])
            world = np.column_stack((x,y))+d["camera"][t]
            valid = np.ones_like(t,dtype=bool)
            for j in (1,2):
                a,b = (world-d["camera"][t+j]).T
                valid &= z["clear"][t+j,b,a]
            for j in range(3):
                a,b = (world-d["camera"][t+j]).T
                mask = z["open"+str(j)]
                np.testing.assert_array_equal(mask[t+j,b,a],valid)
                self.assertEqual(mask.sum(),valid.sum())

    def test_masks_and_trust(self):
        for (w,h,r),(im,m,z,b,d) in self.scenes.items():
            core = np.zeros_like(d["owner"],bool)
            core[4:,5:-5,5:-5] = True
            np.testing.assert_array_equal(core,z["all"])
            np.testing.assert_array_equal(z["missing"]|z["partial"]|z["full"],core)
            for masks in (z,*b.values()):
                for mask in masks.values():
                    self.assertTrue((mask<=core).all())
                    self.assertTrue(mask[:,7:-7,7:-7].any())
            t,y,x = np.indices(core.shape)
            levels = np.array((1.,1.,.25,1.,.75,1.,0.,1.))
            expected = np.where(core & (t<=4+2*r//5),levels[(x//3+y//2+3*t)%8],1.)
            np.testing.assert_array_equal(d["trust"][core],expected[core])
            for mask in (z["alias"],z["illumination"]):
                for slot in (0,1):
                    self.assertEqual(set(d["trust"][mask & (t%2==slot)]),set(g.LEVELS))


if __name__ == "__main__":
    unittest.main()

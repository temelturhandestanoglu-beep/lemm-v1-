"""Prove the input geometry and timing without loading any display algorithm."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

g = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().with_name("ridge_scene.py"))))
PIN = "acc8a5b0c3566c3f1ebedcce2712c50a78426cf628a8d30ed57439ae6708d928"


class Ridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes = {(w,h,r):g.layers(w,h,r) for w,h in g.SIZES for r in g.RATES}

    def test_pin(self):
        info = g.check()
        self.assertEqual((info["sha256"],g.PIN),(PIN,PIN))
        self.assertEqual((info["cases"],info["frames"],info["pixels"]),(32,1088,1131520))
        self.assertEqual(g.PHASES,(0,1))
        self.assertEqual(g.NETWORKS,("wide","fine"))
        self.assertEqual(g.LEVELS,(0.,.125,.5,.875,1.))
        self.assertEqual([info["counts"][k] for k in ("all","thin","aperture","reveal","cut","illumination")],
                         [470400,29128,82424,39600,15680,10016])
        self.assertEqual([info["by_guide"][k]["entirely_other"] for k in g.GUIDES],[2796,24104])
        with self.assertRaises(ValueError):
            g.inputs(32,20,50)

    def test_pair_and_input_scope(self):
        for shape,(im,m,z,b,d) in self.scenes.items():
            a,f,c = g.inputs(*shape)
            self.assertEqual(tuple(a),("event","wall"))
            self.assertEqual(tuple(f),tuple(a))
            np.testing.assert_array_equal(c,d["trust"])
            for key in a:
                np.testing.assert_array_equal(a[key],im[key])
                self.assertEqual(tuple(f[key]),("exact","broken"))
                self.assertTrue(0.<a[key].min() and a[key].max()<1.)
                np.testing.assert_array_equal(a[key][:3],a[key][1:4])
                self.assertEqual(a[key].shape,(*c.shape,3))
                for tag in f[key]:
                    np.testing.assert_array_equal(f[key][tag],m[key][tag])
                    self.assertEqual(f[key][tag].shape,(*c.shape,2))
            for key,x in g.arrays((im,m,z,b,d,a,f,c)):
                self.assertFalse(x.flags.writeable,key)
                self.assertTrue(np.isfinite(x).all(),key)
            np.testing.assert_array_equal(a["event"][~d["owner"]],a["wall"][~d["owner"]])
            self.assertFalse((d["aperture"]&d["owner"]).any())
            self.assertTrue((z["aperture"]<=z["clear"]).all())
            self.assertTrue((z["thin"]<=z["covered"]).all())
            self.assertTrue((z["thin"]&z["rim"]).any())

    def test_cut_and_illumination(self):
        for (w,h,r),(im,m,z,groups,d) in self.scenes.items():
            cut = 4+3*r//8
            self.assertEqual(np.flatnonzero(np.diff(d["shot"])).tolist(),[cut-1])
            self.assertTrue(d["cut"][cut].all() and d["cut"].sum()==w*h)
            self.assertTrue((d["trust"][cut]==0.).all())
            self.assertFalse((z["valid"]&z["cut"]).any())
            for label in ("reveal","hide","motion","brake","open0","open1","open2"):
                self.assertFalse((z[label]&z["cut"]).any())
            for key in im:
                self.assertFalse(np.array_equal(im[key][cut-1],im[key][cut]))
                np.testing.assert_array_equal(im[key][z["final"]],np.roll(im[key],1,axis=0)[z["final"]])
                for mv in m[key].values():
                    self.assertFalse(mv[cut].any())
                    self.assertFalse(mv[z["final"]].any())
            for guide in groups.values():
                for mask in guide.values():
                    self.assertFalse(mask[cut].any())
            t,y,x = np.where(z["illumination"])
            self.assertTrue(len(t)>0 and np.all(~d["owner"][t-1,y,x]))
            np.testing.assert_array_equal(d["stone"][t,y,x],d["stone"][t-1,y,x])
            self.assertTrue((d["tint"][t,y,x]!=d["tint"][t-1,y,x]).all())
            self.assertTrue((im["wall"][t,y,x]!=im["wall"][t-1,y,x]).any(-1).all())
            np.testing.assert_array_equal(im["event"][z["stable_halt"]],
                                          np.roll(im["event"],1,axis=0)[z["stable_halt"]])
            self.assertTrue((z["illumination"]<=z["halt"]).all())

    def test_depth_and_motion(self):
        for (w,h,r),(_,m,z,b,d) in self.scenes.items():
            self.assertTrue((d["near"]<d["far"]).all())
            np.testing.assert_array_equal(d["depth"],np.where(d["owner"],d["near"][:,None,None],
                                                              d["far"][:,None,None]))
            for plane,p in (("wall_pos",d["camera"]),
                            ("strip_pos",d["camera"]*d["far"][:,None]/d["near"][:,None]-d["slide"])):
                self.assertLessEqual(abs(p-d[plane]).max(),1./128.+1.e-14)
            for span in (slice(3,4+r//4),slice(4+3*r//8,5+5*r//8)):
                speed = np.linalg.norm(np.diff(d["camera"][span],axis=0),axis=-1)
                self.assertTrue((speed>0.).all() and (np.diff(speed)<0.).all())
            t,y,x = np.where(z["valid"])
            for name in m:
                visible = d["owner"] if name=="event" else np.zeros_like(d["owner"])
                pos = np.where(visible[t,y,x,None],d["strip_pos"][t],d["wall_pos"][t])
                old = np.where(visible[t,y,x,None],d["strip_pos"][t-1],d["wall_pos"][t-1])
                exact,broken = m[name].values()
                np.testing.assert_array_equal(exact[t,y,x],pos-old)
                prior = .5*np.rint(2*exact[t-1,y,x])
                prior[(x//3-y//4+t)%6==0] = 0.
                np.testing.assert_array_equal(broken[t,y,x],prior)
                self.assertTrue((abs(exact[t,y,x]-broken[t,y,x])>.25).any())
                self.assertFalse(exact[z["halt"]].any())
                self.assertTrue(broken[z["halt"]].any() or name=="wall")
                self.assertLessEqual(max(abs(broken).max(),abs(exact).max()),3.5)

    def test_physical_visibility(self):
        for (w,h,r),(im,m,z,groups,d) in self.scenes.items():
            def projected(points,k):
                a,b = ((points+d["strip_pos"][k]+.5)/(w/32.)).T
                return g.stencil(a,b,d["shot"][k])[0]
            t,y,x = np.where(z["valid"])
            world = np.column_stack((x,y))+d["wall_pos"][t]
            old = projected(world-d["wall_pos"][t-1],t-1)
            current = d["owner"][t,y,x]
            np.testing.assert_array_equal(z["reveal"][t,y,x],old&~current)
            np.testing.assert_array_equal(z["hide"][t,y,x],~old&current)
            t,y,x = np.where(z["reveal"])
            world = np.column_stack((x,y))+d["wall_pos"][t]
            ok = np.ones(len(t),dtype=bool)
            for j in (1,2):
                uv = world-d["wall_pos"][t+j]
                a,b = np.floor(uv+.5).astype(int).T
                ok &= (d["shot"][t]==d["shot"][t+j]) & ~projected(uv,t+j) & z["clear"][t+j,b,a]
            for j in range(3):
                k = t[ok]+j
                a,b = np.floor(world[ok]-d["wall_pos"][k]+.5).astype(int).T
                mark = z["open"+str(j)]
                self.assertEqual(mark.sum(),len(k))
                self.assertTrue(mark[k,b,a].all() and (mark<=z["clear"]).all())

    def test_motion_support_and_masks(self):
        for (w,h,r),(im,m,z,groups,d) in self.scenes.items():
            core = np.zeros_like(d["owner"])
            core[4:,5:-5,5:-5] = True
            np.testing.assert_array_equal(core,z["all"])
            np.testing.assert_array_equal(z["valid"]|z["cut"],core)
            np.testing.assert_array_equal(z["partial"]|z["full"]|z["missing"],core)
            np.testing.assert_array_equal(z["motion"]|z["halt"]|z["final"]|z["cut"],core)
            for masks in (z,*groups.values()):
                for key,mask in masks.items():
                    self.assertTrue((mask<=core).all() and mask[:,7:-7,7:-7].any(),key)
            t,y,x = np.where(z["valid"])
            for guide,masks in groups.items():
                motion = m["event"][guide][t,y,x]
                u,v = (np.column_stack((x,y))+motion).T
                a,b = np.floor(u).astype(int),np.floor(v).astype(int)
                wrong = np.zeros(len(t))
                for j,wy in enumerate((1.-(v-b),v-b)):
                    for i,wx in enumerate((1.-(u-a),u-a)):
                        prior = d["owner"][t-1,b+j,a+i]
                        wrong += wx*wy*(prior!=d["owner"][t,y,x])
                np.testing.assert_array_equal(wrong>0.,masks["other"][t,y,x])
                np.testing.assert_array_equal(wrong==1.,masks["entirely_other"][t,y,x])
                np.testing.assert_array_equal(masks["mixed"]|masks["entirely_other"],masks["other"])
                np.testing.assert_array_equal(masks["other"]|masks["same"],z["valid"])


if __name__=="__main__":
    unittest.main()

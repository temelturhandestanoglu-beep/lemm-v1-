"""Latticewall input and geometry checks. No method or scoring dependency."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

G = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("latticewall_scene.py"))))
PIN = "a72e17b8c6f1b518b03209399385048e9f768c501037e70d70e27ae8ced4e925"


class Latticewall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,hz):G.layers(w,h,hz) for w,h in G.SIZES for hz in G.RATES}

    def test_pin(self):
        doc = G.check()
        self.assertEqual((G.PIN,doc["sha256"]),(PIN,PIN))
        self.assertEqual((G.SIZES,G.RATES,G.GUIDES),(((30,20),(36,24)),(20,30),("exact","broken")))
        self.assertEqual((G.NETWORKS,G.PHASES,G.STREAMS),(("wide","fine"),(0,1),("event","fence","actor")))
        self.assertEqual((G.SAMPLES,G.WARM,G.MARGIN,G.PATCH),(8,4,5,5))
        self.assertEqual((doc["cases"],doc["frames"],doc["pixels"]),(32,848,620736))
        self.assertEqual([doc["counts"][k] for k in ("all","crossing","uncover_actor","cover_actor",
            "reveal","joint_reveal","open0","full_wrong","full_lost","final")],
            [203040,9248,5000,5248,26216,744,7448,52960,1520,36096])
        with self.assertRaises(ValueError):
            G.inputs(30,20,24)
        with self.assertRaises(ValueError):
            G.inputs(30,24,20)

    def test_rgb(self):
        for shape,data in self.data.items():
            im,m,z,_,d = data
            self.assertEqual(tuple(im),G.STREAMS)
            self.assertEqual(tuple(m),G.STREAMS)
            for key,arr in G.arrays(data):
                self.assertFalse(arr.flags.writeable,key)
                self.assertTrue(np.isfinite(arr).all(),key)
            for k,x in im.items():
                self.assertEqual(x.shape,(*d["trust"].shape,3))
                self.assertTrue(0.<x.min()<=x.max()<1.)
                np.testing.assert_array_equal(x[1:4],x[:3])
                np.testing.assert_array_equal(x[z["final"]],np.roll(x,1,axis=0)[z["final"]])
                self.assertFalse(any(v[z["final"]].any() for v in m[k].values()))
            for other,mask in (("fence",d["mass"][...,1]==0.),("actor",d["wire"]==0.)):
                np.testing.assert_array_equal(im["event"][mask],im[other][mask])
            flat = im["event"][z["flat"]]
            np.testing.assert_array_equal(flat,np.broadcast_to(np.array([21.,28.,37.])/255.,flat.shape))
            self.assertTrue((d["stripe"]<=d["mass"][...,1]).all())
            self.assertTrue((d["cool"]+d["knot"]<=d["wire"]).all())
        x,v,c = G.inputs(30,20,20)
        im,m,_,_,d = self.data[30,20,20]
        for (key,a),(other,b) in zip(G.arrays((x,v,c)),G.arrays((im,m,d["trust"])),strict=True):
            self.assertFalse(a.flags.writeable)
            self.assertEqual(key,other)
            np.testing.assert_array_equal(a,b)

    def test_timeline(self):
        for (w,h,hz),(_,mv,z,_,d) in self.data.items():
            n = hz//10
            tick = d["tick"]
            np.testing.assert_array_equal(tick,np.arange(-3,9*n+1))
            def frames(name):
                return np.flatnonzero(z[name].any((1,2))).tolist()
            self.assertEqual(frames("halt1"),[4+2*n])
            self.assertEqual(frames("restart"),[4+4*n])
            self.assertEqual(frames("halt2"),[4+6*n])
            self.assertEqual(frames("final"),list(range(5+7*n,4+9*n)))
            vel = -d["delta"]
            moving = (tick>0)&(tick<=7*n)
            self.assertTrue((vel[moving,2,0]>0.).all() and (vel[moving,1,0]<0.).all())
            self.assertFalse(vel[~moving].any())
            np.testing.assert_array_equal(vel[:,0,0]<0.,z["pan"].any((1,2)))
            for stop in ("halt1","halt2"):
                i = frames(stop)[0]
                self.assertLess(vel[i-1,0,0],0.)
                self.assertFalse(vel[i,0].any())
                self.assertTrue((z["full_wrong"]&z[stop]).any())
                for k in mv:
                    np.testing.assert_array_equal(mv[k]["broken"][i],mv[k]["exact"][i-1])

    def test_surfaces(self):
        for _,mv,z,_,d in self.data.values():
            a,f,h = d["actor"],d["wire"],d["overlap"]
            self.assertTrue((h<=np.minimum(a,f)).all())
            m = d["mass"]
            np.testing.assert_array_equal(m[...,1],a-h)
            np.testing.assert_array_equal(m[...,2],f)
            np.testing.assert_array_equal(m.sum(-1),1.)
            np.testing.assert_array_equal(m*64.,np.rint(m*64.))
            self.assertGreaterEqual(m.min(),0.)
            owner = np.where((f>=m[...,1])&(f>=m[...,0]),2,(m[...,1]>=m[...,0]).astype(int))
            np.testing.assert_array_equal(d["owner"],owner)
            for k,ids in (("event",owner),("actor",(a>=.5).astype(int)),("fence",2*(f>=.5).astype(int))):
                t,b,x = np.where(z["all"])
                layer = ids[t,b,x]
                ref = d["pos"][t-1,layer]-d["pos"][t,layer]
                np.testing.assert_array_equal(mv[k]["exact"][t,b,x],ref)
                for v in mv[k].values():
                    self.assertLess(abs(v).max(),G.MARGIN)

    def test_prior_geometry(self):
        # Reconstruct the previous occlusion of the wall and of the actor
        # independently from the two translations at the same subpixel.
        step = (np.arange(8)+.5)/8.
        dy,dx = (q.ravel() for q in np.meshgrid(step,step,indexing="ij"))
        for (w,h,hz),(_,_,z,_,d) in self.data.items():
            for mask in ("open0","joint_reveal","uncover_actor","cover_actor","crossing","full_lost"):
                t,y,x = np.argwhere(z[mask])[::5].T
                p = d["pos"]
                def points(owner,prior,j):
                    shift = p[t-1,owner]-p[t,owner] if prior else np.zeros((len(t),2))
                    a,b = (shift-p[t-int(prior),j]).T
                    return ((x+a)[:,None]+dx)*30./w,((y+b)[:,None]+dy)*30./w
                prior = G.wire(*points(0,True,2))[0]
                old = G.runner(*points(0,True,1))[0]&~prior
                seen = G.wire(*points(1,True,2))[0]&G.runner(*points(1,False,1))[0]
                for k,v in (("prior_actor",old),("prior_wire",prior),("prior_over",seen)):
                    np.testing.assert_array_equal(d[k][t,y,x],v.mean(-1))

    def test_openings(self):
        for _,_,z,_,d in self.data.values():
            np.testing.assert_array_equal(z["actor_reveal"]|z["fence_reveal"],z["reveal"])
            np.testing.assert_array_equal(z["actor_reveal"]&z["fence_reveal"],z["joint_reveal"])
            self.assertTrue((z["uncover_actor"]<=z["body_only"]).all())
            self.assertTrue((z["cover_actor"]<=z["crossing"]).all())
            t,b,a = np.where(z["open0"])
            self.assertTrue(z["reveal"][t,b,a].all())
            for j in range(3):
                np.testing.assert_array_equal(d["pos"][t,0],d["pos"][t+j,0])
                np.testing.assert_array_equal(z["open"+str(j)],np.roll(z["open0"],j,axis=0))
                self.assertTrue(z["clear"][t+j,b,a].all())

    def test_full_mismatch(self):
        for _,mv,z,by,d in self.data.values():
            t,y,x = np.where(z["all"])
            self.assertEqual(tuple(np.unique(d["trust"])),G.LEVELS)
            self.assertTrue((d["trust"][z["final"]]==1.).all())
            exact,broken = (mv["event"][k] for k in G.GUIDES)
            np.testing.assert_array_equal(z["full_wrong"],z["full"]&(exact!=broken).any(-1))
            support = []
            for k,v in mv["event"].items():
                h = d["owner"][t,y,x]
                a,b = (np.column_stack((x,y))+v[t,y,x]).T
                left,top = a.astype(int),b.astype(int)
                u,r = a-left,b-top
                out = np.zeros(len(x))
                for j,wy in enumerate((1.-r,r)):
                    for i,wx in enumerate((1.-u,u)):
                        out += wx*wy*d["mass"][t-1,top+j,left+i,h]
                support.append(out)
                np.testing.assert_array_equal(by[k]["other"][t,y,x],out<1.)
                np.testing.assert_array_equal(by[k]["weak"][t,y,x],out<.25)
                np.testing.assert_array_equal(by[k]["full_weak"],by[k]["weak"]&z["full"])
            lost = (support[0]>=.5)&(support[1]==0.)&(d["trust"][t,y,x]==1.)
            np.testing.assert_array_equal(lost,z["full_lost"][t,y,x])
            self.assertTrue((z["full_lost"]<=z["full_wrong"]).all())

    def test_coverage(self):
        for shape,(_,_,z,by,_) in self.data.items():
            for table in (z,*by.values()):
                for k,v in table.items():
                    self.assertTrue(v[:,7:-7,7:-7].any(),(shape,k))
                    self.assertTrue((v<=z["all"]).all(),k)
            np.testing.assert_array_equal(z["partial"]|z["missing"]|z["full"],z["all"])
            np.testing.assert_array_equal(z["clear"]|z["actor"]|z["fence"],z["all"])


if __name__=="__main__":
    unittest.main()

"""Independent geometry checks for Canopy. No candidate, target or old score is loaded."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

G = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("canopy_scene.py"))))
PIN = "db3eba9fcfc67d4e282850051b1abe3376a2cfbdba15bf5c2699f76d28f64035"


class Canopy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    def test_lock(self):
        data = G.check()
        self.assertEqual(G.PIN,PIN)
        self.assertEqual(data["sha256"],PIN)
        self.assertEqual((data["cases"],data["frames"],data["pixels"]),(32,928,1027296))
        self.assertEqual(G.STREAMS,("event","hue","wall"))
        self.assertEqual((G.NETWORKS,G.PHASES,G.GUIDES),(("wide","fine"),(0,1),("exact","broken")))
        self.assertEqual((G.SAMPLES,G.MARGIN,G.WARM,G.PATCH),(4,5,4,5))
        self.assertEqual(G.LEVELS,(0.,.25,.5,.75,1.))
        self.assertEqual([data["counts"][k] for k in ("all","thin","flat_reveal","flat_trail",
                          "hue_remote","hue_departed","coverage_change")],
                         [425600,26704,3872,4560,223576,6168,52912])
        with self.assertRaises(ValueError):
            G.inputs(36,24,40)

    def test_inputs(self):
        for shape,data in self.data.items():
            im,m,z,_,d = data
            a,f,c = G.inputs(*shape)
            self.assertEqual(tuple(a),G.STREAMS)
            self.assertEqual(tuple(f),G.STREAMS)
            np.testing.assert_array_equal(c,d["trust"])
            self.assertEqual(set(np.unique(c)),set(G.LEVELS))
            for key in a:
                self.assertEqual(a[key].shape,(*c.shape,3))
                self.assertTrue(0.<a[key].min()<a[key].max()<1.)
                np.testing.assert_array_equal(a[key],im[key])
                np.testing.assert_array_equal(a[key][z["clear"]],im["wall"][z["clear"]])
                self.assertEqual(tuple(f[key]),G.GUIDES)
                for g in f[key]:
                    self.assertEqual(f[key][g].shape,(*c.shape,2))
                    np.testing.assert_array_equal(f[key][g],m[key][g])
            for k,v in G.arrays((data,a,f,c)):
                self.assertFalse(v.flags.writeable,k)
                self.assertTrue(np.isfinite(v).all(),k)

    def test_hue_and_footprint(self):
        weights = np.array([2126,7152,722])
        self.assertEqual(np.diff(G.PAINT,axis=0)[0]@weights,0)
        for im,m,z,_,d in self.data.values():
            delta = im["event"]-im["hue"]
            np.testing.assert_allclose(delta@weights,0.,rtol=0.,atol=2.e-12)
            np.testing.assert_allclose(delta*255.,d["pigment"][...,None]*np.subtract(*G.PAINT),
                                       rtol=0.,atol=1.e-12)
            dye = (delta!=0.).any(-1)
            occ = np.zeros_like(dye)
            for y in range(-3,4):
                for x in range(-3,4):
                    if abs(x)+abs(y)<=3:
                        occ |= np.roll(dye,(y,x),(1,2))
            np.testing.assert_array_equal(z["hue_remote"],z["clear"]&~occ)
            np.testing.assert_array_equal(z["hue_departed"],z["hue_remote"]&np.roll(occ,1,axis=0))
            for g in G.GUIDES:
                np.testing.assert_array_equal(m["event"][g],m["hue"][g])
            t,y,x = np.where(z["still_near"])
            for key in im:
                np.testing.assert_allclose(im[key][t,y,x],im[key][t-1,y,x],rtol=0.,atol=1.e-12)

    def test_timing(self):
        for (w,h,hz),(im,m,z,_,d) in self.data.items():
            n = hz//15
            first = G.WARM
            velocity = np.diff(d["camera"],axis=0,prepend=d["camera"][:1])
            self.assertTrue((abs(velocity)<.5).all())
            self.assertTrue((np.diff(velocity[first:first+3*n,0])<0.).all())
            self.assertTrue((velocity[first+3*n:first+4*n]==0.).all())
            jiggle = velocity[first+4*n:first+6*n,0]
            self.assertTrue((jiggle[1:]*jiggle[:-1]<0.).all())
            self.assertTrue((velocity[first+6*n:first+8*n,0]<0.).all())
            self.assertTrue((velocity[first+8*n:]==0.).all())
            self.assertTrue((d["trust"][z["final"]]==1.).all())
            np.testing.assert_array_equal(z["all"],z["motion"]|z["halt"]|z["final"])
            np.testing.assert_array_equal(z["motion"],z["brake"]|z["pause"]|z["jitter"]|z["restart"])
            for key in im:
                np.testing.assert_array_equal(im[key][:3],im[key][1:4])
                np.testing.assert_array_equal(im[key][z["final"]],np.roll(im[key],1,axis=0)[z["final"]])
                self.assertFalse(m[key]["broken"][z["final"]].any())
                self.assertFalse(m[key]["exact"][z["halt"]].any())

    def test_sample_motion(self):
        for im,m,z,groups,d in self.data.values():
            fg = d["figure"]+d["plant"]
            self.assertTrue((fg<=1.).all())
            self.assertTrue((d["hair"]<=d["figure"]).all())
            self.assertTrue((d["pigment"]<=fg).all())
            np.testing.assert_array_equal(fg*16,np.rint(fg*16))
            t,y,x = np.where(z["clear"])
            for k in G.GUIDES:
                mv = m["event"][k]
                self.assertTrue((abs(mv)<G.MARGIN).all())
                if k=="exact":
                    for j,key in enumerate(("camera","actor_pos","leaf_pos")):
                        a,b,c = np.where(z["all"]&(d["owner"]==j))
                        np.testing.assert_array_equal(mv[a,b,c],d[key][a]-d[key][a-1])
                u,v = (np.column_stack((x,y))+mv[t,y,x]).T
                a,b = u.astype(int),v.astype(int)
                hits = np.zeros(len(t))
                for j,wy in enumerate((1.-(v-b),v-b)):
                    for i,wx in enumerate((1.-(u-a),u-a)):
                        hits += wy*wx*fg[t-1,b+j,a+i]
                np.testing.assert_array_equal(hits>0.,groups[k]["other"][t,y,x])
                np.testing.assert_array_equal(groups[k]["other"]|groups[k]["same"],z["clear"])

    def test_causes_and_reveals(self):
        for im,m,z,b,d in self.data.values():
            for table in (z,*b.values()):
                for k,mask in table.items():
                    self.assertTrue((mask<=z["all"]).all() and mask[:,7:-7,7:-7].any(),k)
            for k in ("camera_only","shadow_only","both_change"):
                t,a,u = np.where(z[k])
                now = im["wall"][t,a,u]
                old = im["wall"][t-1,a,u]
                counter = d["unchanged_light"][t,a,u]
                shift = abs(counter-old).max(-1)>G.EPS/255.
                shade = abs(counter-now).max(-1)>G.EPS/255.
                self.assertTrue(np.all(shift==(k!="shadow_only")))
                self.assertTrue(np.all(shade==(k!="camera_only")))
            np.testing.assert_array_equal(z["actor_reveal"]|z["plant_reveal"],z["reveal"])
            self.assertTrue((z["flat_reveal"]<=z["actor_reveal"]).all())
            for k in ("flat_reveal","flat_trail"):
                np.testing.assert_allclose(im["event"][z[k]]*255.-np.array([24.5,28.,35.]),
                                           0.,atol=1.e-12,rtol=0.)
            t,y,x = np.where(z["flat_trail"])
            self.assertTrue((d["figure"][t[:,None]-[1,2,3],y[:,None],x[:,None]]>0.).any(1).all())
            self.assertFalse(z["near"][z["flat_trail"]].any())
            t,y,x = np.where(z["open0"])
            self.assertTrue(z["reveal"][t,y,x].all())
            world = np.column_stack((x,y))+d["camera"][t]
            for j in (1,2):
                indices = np.floor(world-d["camera"][t+j]+.5).astype(int)
                a,b = indices.T
                target = z["open"+str(j)]
                self.assertEqual(int(target.sum()),len(t))
                self.assertTrue(target[t+j,b,a].all() and z["clear"][t+j,b,a].all())
                self.assertTrue(d["future"+str(j)][t,y,x].all())


if __name__=="__main__":
    unittest.main()

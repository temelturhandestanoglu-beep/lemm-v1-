"""Check Loopshade without loading any method, regression record or score."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
G = SimpleNamespace(**runpy.run_path(str(D/"loopshade_scene.py")))
PIN = "f6b454aa60452f46c359daafaa8195e9cbf5f122d5bd6d99622cc2fa58b5d12f"


class Loopshade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,hz):G.layers(w,h,hz) for w,h in G.SIZES for hz in G.RATES}

    def test_pin(self):
        doc = G.check()
        self.assertEqual(json.loads((D/"evidence/loopshade_scene.json").read_text()),doc)
        self.assertEqual((G.PIN,doc["sha256"]),(PIN,PIN))
        self.assertEqual((G.SIZES,G.RATES,G.GUIDES),(((28,20),(35,25)),(26,39),("exact","broken")))
        self.assertEqual((G.NETWORKS,G.PHASES,G.STREAMS),(("wide","fine"),(0,1),("event","wall","steady")))
        self.assertEqual((G.SAMPLES,G.WARM,G.MARGIN,G.PATCH,G.EPS),(8,4,5,5,1.e-10))
        self.assertEqual((doc["cases"],doc["frames"],doc["pixels"]),(32,816,585480))
        keys = ("all","clear","slit","hair","switch","open0","home1_covered","home2_covered",
                "full_wrong","full_lost","final")
        self.assertEqual([doc["counts"][k] for k in keys],
                         [190920,121720,17512,31200,5760,672,2280,1216,73864,2400,35520])
        for spec in ((28,20,30),(35,20,26)):
            with self.assertRaises(ValueError):
                G.inputs(*spec)

    def test_contract(self):
        for data in self.data.values():
            images,mv,z,_,d = data
            self.assertEqual((tuple(images),tuple(mv)),(G.STREAMS,G.STREAMS))
            for name,a in G.arrays(data):
                self.assertFalse(a.flags.writeable,name)
                self.assertTrue(np.isfinite(a).all(),name)
            for key,x in images.items():
                self.assertTrue(0.<x.min()<x.max()<1.)
                self.assertEqual(x.shape,(*d["trust"].shape,3))
                np.testing.assert_array_equal(x[1:4],x[:3])
                np.testing.assert_array_equal(x[z["final"]],np.roll(x,1,axis=0)[z["final"]])
                for field in mv[key].values():
                    self.assertLess(abs(field).max(),5.)
                    self.assertFalse(field[z["final"]].any())
            self.assertTrue((d["hair"]<=d["body"]).all())
            self.assertTrue((d["slit"]+d["body"]<=1.).all())
            self.assertTrue((d["lit"]+d["body"]<=1.).all())
            for key in ("body","hair","slit","prior","prior_hair","passage","lit"):
                np.testing.assert_array_equal(d[key]*64,np.rint(d[key]*64))
        a,v,c = G.inputs(28,20,26)
        images,mv,_,_,d = self.data[28,20,26]
        for (key,x),(other,y) in zip(G.arrays((a,v,c)),G.arrays((images,mv,d["trust"])),strict=True):
            self.assertEqual(key,other)
            self.assertFalse(x.flags.writeable)
            np.testing.assert_array_equal(x,y)

    def test_path(self):
        for (_,_,hz),(_,mv,z,_,d) in self.data.items():
            n = hz//13
            tick = d["tick"]
            np.testing.assert_array_equal(tick,np.arange(-3,7*n+5))
            def frames(key):
                return np.flatnonzero(z[key].any((1,2))).tolist()
            self.assertEqual(frames("brake"),list(range(n+4,2*n+4)))
            self.assertEqual(frames("pause"),list(range(2*n+4,3*n+4)))
            self.assertEqual(frames("halt"),[2*n+4])
            self.assertEqual(frames("reverse1"),[3*n+4])
            self.assertEqual(frames("reverse2"),[6*n+4])
            self.assertEqual(frames("final"),list(range(7*n+4,7*n+8)))
            velocity = d["delta"][:,0,0]
            self.assertTrue((np.diff(velocity[4:4+2*n])<0.).all())
            np.testing.assert_array_equal(velocity>0.,((tick>0)&(tick<=2*n))|((tick>6*n)&(tick<=7*n)))
            np.testing.assert_array_equal(velocity<0.,(tick>3*n)&(tick<=6*n))
            for k in ("halt","reverse1","reverse2"):
                i = frames(k)[0]
                self.assertTrue((z[k]&z["full_wrong"]).any())
                for v in mv.values():
                    np.testing.assert_array_equal(v["broken"][i],v["exact"][i-1])

    def test_returns(self):
        for (_,_,hz),(images,_,z,_,d) in self.data.items():
            n = hz//13
            for key,tip in (("home1",5*n),("home2",7*n)):
                i = tip+3
                self.assertTrue(z[key][i].any())
                self.assertTrue((z[key]<=z["full"]).all())
                self.assertEqual(d["anchor"][i],3-tip%2)
                self.assertEqual((i-d["anchor"][i])%2,0)
                self.assertEqual(d["sign"][i],0)
                self.assertTrue(d["delta"][i,0].any())
                for pos in (d["pos"],*images.values()):
                    np.testing.assert_array_equal(pos[i],pos[d["anchor"][i]])
                for k in ("steady","wall"):
                    np.testing.assert_array_equal(images["event"][z[key+"_wall"]],images[k][z[key+"_wall"]])
                for group,left in (("wall",""),("flat","flat_")):
                    a,b = (z[key+"_"+left+j] for j in ("covered","exposed"))
                    self.assertFalse((a&b).any())
                    np.testing.assert_array_equal(a|b,z[key+"_"+group])
            np.testing.assert_array_equal(d["pos"][3+5*n],d["pos"][3+7*n])

    def test_controls(self):
        for images,mv,z,_,d in self.data.values():
            event = images["event"]
            clear,off = d["body"]==0.,d["lit"]==0.
            np.testing.assert_array_equal(event[clear],images["wall"][clear])
            np.testing.assert_array_equal(event[off],images["steady"][off])
            np.testing.assert_array_equal((event!=images["steady"]).any(-1),~off)
            for key in G.GUIDES:
                np.testing.assert_array_equal(mv["event"][key],mv["steady"][key])
            self.assertTrue((event[z["shadow"]]<images["steady"][z["shadow"]]).all())
            self.assertTrue((event[z["glare"]]>images["steady"][z["glare"]]).all())
            flat = images["steady"][z["flat"]]
            np.testing.assert_array_equal(flat,np.broadcast_to(np.array([24.,30.,39.])/255.,flat.shape))
            self.assertTrue((z["switch"]<=z["glare"]).all())
            same = z["switch"]&z["halt"]
            self.assertTrue(same.any())
            self.assertTrue(np.roll(z["shadow"],1,axis=0)[same].all())

    def test_footprint(self):
        # Recover a wall point's silhouette analytically, without history interpolation.
        step = (np.arange(8)+.5)/8.
        dy,dx = (k.ravel() for k in np.meshgrid(step,step,indexing="ij"))
        for (w,_,hz),(_,_,z,_,d) in self.data.items():
            n = hz//13
            p = d["pos"]
            def project(t,y,x,source):
                u,v = (p[t,0]-p[source,0]-p[t,1]).T
                return G.figure(((x+u)[:,None]+dx)*28./w,((y+v)[:,None]+dy)*28./w)
            t,y,x = np.where(z["reveal"]|z["full_lost"]|z["slit"])
            recovered = project(t-1,y,x,t)
            for k,val in zip(("prior","prior_hair"),recovered[:2],strict=True):
                np.testing.assert_array_equal(d[k][t,y,x],val.mean(-1))
            np.testing.assert_array_equal(z["reveal"][t,y,x],z["clear"][t,y,x]&recovered[0].any(-1))
            for key,lo,hi in (("home1",0,5*n),("home2",5*n,7*n)):
                t,y,x = np.where(z[key+"_wall"])
                seen = np.zeros(len(t),bool)
                for i in range(4+lo,3+hi):
                    body = project(np.full_like(t,i),y,x,t)[0]
                    seen |= body.any(-1)
                np.testing.assert_array_equal(seen,z[key+"_covered"][t,y,x])

    def test_guides(self):
        for _,mv,z,by,d in self.data.values():
            t,y,x = np.where(z["all"])
            active = d["owner"][t,y,x]
            np.testing.assert_array_equal(active,(d["body"][t,y,x]>=.5).astype(int))
            np.testing.assert_array_equal(d["mass"].sum(-1),1.)
            for k,fields in mv.items():
                actor = active if k!="wall" else np.zeros_like(t)
                pos = d["pos"]
                np.testing.assert_array_equal(fields["exact"][t,y,x],pos[t-1,actor]-pos[t,actor])
            support = []
            for guide,field in mv["event"].items():
                a,b = (np.column_stack((x,y))+field[t,y,x]).T
                left,top = a.astype(int),b.astype(int)
                u,v = a-left,b-top
                total = np.zeros(len(x))
                for j,wy in enumerate((1.-v,v)):
                    for i,wx in enumerate((1.-u,u)):
                        total += wx*wy*d["mass"][t-1,top+j,left+i,active]
                support.append(total)
                np.testing.assert_array_equal(by[guide]["weak"][t,y,x],total<.25)
                np.testing.assert_array_equal(by[guide]["other"][t,y,x],total<1.)
            wrong = (mv["event"]["exact"]!=mv["event"]["broken"]).any(-1)
            np.testing.assert_array_equal(z["full_wrong"],wrong&z["full"])
            lost = (support[0]>=.5)&(support[1]==0.)&(d["trust"][t,y,x]==1.)
            np.testing.assert_array_equal(lost,z["full_lost"][t,y,x])
            self.assertTrue((z["full_lost"]<=z["full_wrong"]).all())

    def test_coverage(self):
        for spec,(_,_,z,groups,d) in self.data.items():
            for table in (z,*groups.values()):
                for key,mask in table.items():
                    self.assertTrue(mask[:,7:-7,7:-7].any(),(spec,key))
                    self.assertTrue((mask<=z["all"]).all(),key)
            self.assertEqual(tuple(np.unique(d["trust"])),G.LEVELS)
            np.testing.assert_array_equal(z["all"],z["missing"]|z["partial"]|z["full"])
            np.testing.assert_array_equal(z["all"],z["clear"]|z["body"])
            t,y,x = np.where(z["open0"])
            self.assertTrue(z["reveal"][t,y,x].all())
            for j in range(3):
                np.testing.assert_array_equal(d["pos"][t,0],d["pos"][t+j,0])
                np.testing.assert_array_equal(z["open"+str(j)],np.roll(z["open0"],j,axis=0))
                self.assertTrue(z["clear"][t+j,y,x].all())


if __name__=="__main__":
    unittest.main()

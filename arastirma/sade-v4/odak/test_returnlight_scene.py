"""Returnlight input, timing, geometry and support checks only."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
G = SimpleNamespace(**runpy.run_path(str(D/"returnlight_scene.py")))
PIN = "c5b2494c8aaedb06e54f40ded4c3794c26f7ce9cca90da4be1be14ea5661a8ea"


class Returnlight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,hz):G.layers(w,h,hz) for w,h in G.SIZES for hz in G.RATES}

    def test_pin(self):
        doc = G.check(self.data)
        self.assertEqual(json.loads((D/"evidence/returnlight_scene.json").read_text()),doc)
        self.assertEqual((G.PIN,doc["sha256"]),(PIN,PIN))
        self.assertEqual((G.SIZES,G.RATES,G.GUIDES),(((26,24),(32,30)),(22,33),("exact","broken")))
        self.assertEqual((G.NETWORKS,G.PHASES,G.STREAMS),(("wide","fine"),(0,1),("event","lamp","wall")))
        self.assertEqual((G.SAMPLES,G.WARM,G.MARGIN,G.PATCH,G.EPS),(8,4,5,5,1.e-10))
        self.assertEqual((doc["cases"],doc["frames"],doc["pixels"]),(32,896,709632))
        keys = ("all","thin","release","reveal","matched3","matched5","matched_flat","matched_mark",
                "short","long","full_wrong","full_lost")
        self.assertEqual([doc["counts"][k] for k in keys],
                         [254976,20464,21248,9984,3968,2048,832,928,31872,84992,60768,4408])
        for spec in ((26,24,30),(32,24,22)):
            with self.assertRaises(ValueError):
                G.inputs(*spec)

    def test_contract(self):
        for data in self.data.values():
            im,guides,z,_,d = data
            self.assertEqual((tuple(im),tuple(guides)),(G.STREAMS,G.STREAMS))
            for name,a in G.arrays(data):
                self.assertFalse(a.flags.writeable,name)
                self.assertTrue(np.isfinite(a).all(),name)
            for k,x in im.items():
                self.assertTrue(0.<x.min()<x.max()<1.)
                self.assertEqual(x.shape,(*d["trust"].shape,3))
                np.testing.assert_array_equal(x[1:4],x[:3])
                np.testing.assert_array_equal(x[z["clear"]],im["wall"][z["clear"]])
                for field in guides[k].values():
                    self.assertLess(abs(field).max(),5.)
                    self.assertFalse(field[z["short"]|z["long"]].any())
            np.testing.assert_array_equal(im["event"][z["wall"]],im["wall"][z["wall"]])
            for key in ("plate","lip","mark","aperture","hidden","flat"):
                np.testing.assert_array_equal(d[key]*64,np.rint(d[key]*64))
            self.assertTrue((d["hidden"]<=np.minimum(d["mark"],d["plate"])).all())
            self.assertTrue((d["lip"]<=d["plate"]).all())
            self.assertTrue((d["plate"]<=d["aperture"]).all())
            v = im["event"][z["flat"]]
            np.testing.assert_array_equal(v,np.broadcast_to(np.array([19.,25.,34.])/255.,v.shape))

    def test_inputs(self):
        key = (26,24,22)
        x,v,c = G.inputs(*key)
        im,m,_,_,d = self.data[key]
        for (p,a),(q,b) in zip(G.arrays((x,v,c)),G.arrays((im,m,d["trust"])),strict=True):
            self.assertEqual(p,q)
            self.assertFalse(a.flags.writeable)
            np.testing.assert_array_equal(a,b)

    def test_phase(self):
        for (_,_,hz),(im,mv,z,_,d) in self.data.items():
            n = hz//11
            refs,cuts = d["refs"],d["cuts"]
            np.testing.assert_array_equal(refs,[3,7+2*n])
            np.testing.assert_array_equal(cuts,[4+2*n,9+4*n])
            a,b = cuts
            self.assertEqual(b+9,len(d["stage"]))
            self.assertEqual((a-refs[0])%2,1)
            self.assertEqual((b-refs[1])%2,0)
            self.assertEqual((refs[1]-refs[0])%2,0)
            self.assertEqual((b-a)%2,1)
            np.testing.assert_array_equal(d["phase_ref"][cuts],[2,3])
            for p in G.PHASES:
                np.testing.assert_array_equal((cuts+p)%2,(d["phase_ref"][cuts]+p)%2)
            first = np.arange(refs[0]+1,a)
            second = np.delete(np.arange(refs[1]+1,b),n)
            for x in (*im.values(),d["stage"],d["pos"]):
                np.testing.assert_array_equal(x[first],x[second])
            for k in G.STREAMS:
                for i in np.flatnonzero(d["stage"]==0):
                    np.testing.assert_array_equal(im[k][i],im["wall"][0])
                    self.assertFalse(mv[k]["exact"][i].any())
                    self.assertTrue((d["trust"][i]==1.).all())
            self.assertTrue((d["plate"][d["stage"]==0]==0.).all())
            for label,cut in zip(("odd","even"),cuts,strict=True):
                self.assertEqual(np.where(z[label].any((1,2)))[0].tolist(),[cut])

    def test_local_match(self):
        for im,mv,z,by,d in self.data.values():
            np.testing.assert_array_equal(z["matched5"],z["odd_matched"]|z["even_matched"])
            self.assertTrue((z["matched5"]<=z["matched3"]).all())
            self.assertTrue((z["matched3"]<=z["reveal"]).all())
            t,y,x = np.where(z["matched5"])
            self.assertTrue((d["plate"][t-1,y,x]==1.).all())
            self.assertTrue((d["plate"][t,y,x]==0.).all())
            # Direct patch lookups at both frames, independent of the mask generator.
            for dy in range(-2,3):
                for dx in range(-2,3):
                    for offset in (-1,0):
                        p = t+offset,y+dy,x+dx
                        np.testing.assert_array_equal(im["event"][p],im["lamp"][p])
            self.assertTrue((im["event"][t-2,y,x]!=im["lamp"][t-2,y,x]).any(-1).all())
            self.assertTrue((mv["event"]["exact"][t-1,y,x]!=mv["lamp"]["exact"][t-1,y,x]).any(-1).all())
            np.testing.assert_array_equal(by["exact"]["matched_guide"],z["matched5"])
            np.testing.assert_array_equal(by["broken"]["matched_guide"][t,y,x],(x+y)%3==0)
            self.assertTrue((im["event"][t-1,y,x]>im["event"][t,y,x]).all())
            a,b = d["cuts"]
            np.testing.assert_array_equal(z["matched5"][a],z["matched5"][b])
            for k in G.STREAMS:
                np.testing.assert_array_equal(im[k][a-2:a+1],im[k][b-2:b+1])

    def test_stops(self):
        for im,_,z,_,d in self.data.values():
            a,b = d["cuts"]
            for label,i,length in (("short",a,3),("long",b,8)):
                self.assertEqual(np.flatnonzero(z[label].any((1,2))).tolist(),list(range(i+1,i+length+1)))
                for j in range(1,length+1):
                    np.testing.assert_array_equal(z[label+str(j)][i+j],z["all"][i])
                    for k,v in im.items():
                        np.testing.assert_array_equal(v[i+j],v[i])
                self.assertTrue((z[label+"_flat"]&z[label+"_matched"]).any())
                self.assertTrue((z[label+"_mark"]&z[label+"_matched"]).any())
            for prefix,i in (("odd",a),("even",b)):
                for j in range(4):
                    np.testing.assert_array_equal(z[prefix+"_open"+str(j)],np.roll(z[prefix+"_matched"],j,axis=0))
            np.testing.assert_array_equal(z["final"],z["long"])

    def test_support(self):
        for _,mv,z,by,d in self.data.values():
            t,y,x = np.where(z["all"])
            visible = d["owner"][t,y,x]
            np.testing.assert_array_equal(visible,(d["plate"][t,y,x]>=.5).astype(int))
            np.testing.assert_array_equal(d["mass"].sum(-1),1.)
            for k,g in mv.items():
                layer = visible if k=="event" else np.zeros_like(t)
                p = d["pos"]
                np.testing.assert_array_equal(g["exact"][t,y,x],p[t-1,layer]-p[t,layer])
            support = []
            for key,field in mv["event"].items():
                a,b = (np.column_stack((x,y))+field[t,y,x]).T
                left,top = a.astype(int),b.astype(int)
                u,v = a-left,b-top
                total = np.zeros(len(x))
                for j,wy in enumerate((1.-v,v)):
                    for i,wx in enumerate((1.-u,u)):
                        total += wx*wy*d["mass"][t-1,top+j,left+i,visible]
                support.append(total)
                np.testing.assert_array_equal(by[key]["weak"][t,y,x],total<.25)
                np.testing.assert_array_equal(by[key]["other"][t,y,x],total<1.)
            diff = (mv["event"]["exact"]!=mv["event"]["broken"]).any(-1)
            np.testing.assert_array_equal(z["full_wrong"],diff&z["full"])
            lost = (support[0]>=.5)&(support[1]==0.)&(d["trust"][t,y,x]==1.)
            np.testing.assert_array_equal(lost,z["full_lost"][t,y,x])

    def test_coverage(self):
        for spec,(_,_,z,b,d) in self.data.items():
            for table in (z,*b.values()):
                for key,mask in table.items():
                    self.assertTrue(mask[:,7:-7,7:-7].any(),(spec,key))
                    self.assertTrue((mask<=z["all"]).all(),key)
            self.assertEqual(tuple(np.unique(d["trust"])),G.LEVELS)
            np.testing.assert_array_equal(z["all"],z["missing"]|z["partial"]|z["full"])
            np.testing.assert_array_equal(z["all"],z["active"]|z["release"]|z["short"]|z["long"])


if __name__=="__main__":
    unittest.main()

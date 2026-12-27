"""Input tests only. Neither the Vulkan renderer nor any model is executed."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

import numpy as np

L = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("lantern27.py"))))
PIN = "071db0e8874ae64ba97d98783676c0b1f6be530647e6d79f646bc42989cd0aee"


class Lantern(unittest.TestCase):
    def test_cpp_inputs(self):
        self.assertEqual(sha256(L.RECORD.read_bytes()).hexdigest(), PIN)
        doc = L.check()
        self.assertEqual(doc, json.loads(L.RECORD.read_bytes()))
        self.assertEqual(doc["size"], [400, 224])
        self.assertEqual((doc["frames"], doc["centers"], doc["paired_observations"],
                          doc["bytes_per_method"], doc["frames_per_method"]),
                         (20, 32746, 196476, 1178856, 160))

    def test_isolated_host(self):
        self.assertIn("W = 400, H = 224, Length = 20", L.fixture())
        self.assertIn("i%Length==0", L.fixture())
        src = L.harness()
        for text in ("frames==160*count", "frames 4 scenes 0 locked", "checkWall27(bare,t)",
                     "run(gpu,net,tap,argv[id+2],3,front,true)", "equalInputs(ref,scene);equalInputs(bare,wall);"):
            self.assertIn(text, src)
        self.assertNotIn("Gpu gpu", L.harness(cpu=True))
        self.assertNotIn("lab.inc", L.harness(cpu=True))
        self.assertIn("Length==12", L.P.harness())
        with self.assertRaises(ValueError):
            L.harness(L.P.AFTER.read_text().replace("worst>2", "worst>3"))

    def test_visible_physical_centers(self):
        # An independent forward scan of all possible starts, excluding later nearby cover.
        for case, count in zip(L.CASES[:2], (9101,7272), strict=True):
            event = L.parts(case)[1]
            bits = L.layers(event)
            starts = np.zeros((L.H, L.W), np.int32)
            for t in range(1,L.LENGTH-L.AGES+1):
                y,x = np.nonzero((bits[t-1] != 0) & (bits[t] == 0))
                later = (bits[t:] != 0).any(0)
                clear = np.logical_and.reduce([~later[y+v,x+u] for v in range(-2,3) for u in range(-2,3)])
                starts[y[clear],x[clear]] = t
            y,x = np.nonzero(starts)
            self.assertEqual(len(x), count)
            np.testing.assert_array_equal(L.coordinates(case), np.column_stack((x,y,starts[y,x])))
            np.testing.assert_array_equal(L.coordinates(case), L.coordinates("shadow/"+event))
            self.assertFalse(bits[:,:,330:].any())
            self.assertEqual(starts.max(), 7 if event=="fps30" else 14)
            g = L.groups(case)
            self.assertTrue(all(v.any() for v in g.values()))
            for names in (("dark","grain","line"), ("panel","jaw","far"), ("even","odd")):
                self.assertTrue((sum(g[k].astype(int) for k in names)==1).all())

    def test_shared_instants(self):
        for s in L.SURFACES:
            for t in range(10):
                q = 2*t
                slow = L.planes(s+"/fps30",t)
                fast = L.planes(s+"/fps60",q)
                np.testing.assert_array_equal(slow[0],fast[0])
                np.testing.assert_array_equal(slow[2],fast[2])
                if t:
                    # Displacement over 1/30 s is the sum over two 1/60 s intervals per rigid part.
                    d = L.position("fps60",q-2)-L.position("fps60",q)
                    obj = L.owner(L.layers("fps30")[t])
                    for i in range(3):
                        self.assertTrue((slow[1][obj==i]==d[i]).all())
            self.assertFalse(L.planes(s+"/fps60",7)[1].any())
            self.assertFalse(L.planes(s+"/fps60",8)[1].any())
            self.assertTrue(L.planes(s+"/fps60",9)[1].any())
            self.assertFalse(L.planes(s+"/fps60",15)[1].any())

    def test_back_projection(self):
        for event in L.EVENTS:
            prev = None
            for t in range(L.LENGTH):
                colour,motion,depth = L.planes("flare/"+event,t)
                obj = L.owner(L.layers(event)[t])
                self.assertTrue((depth[obj==-1]==.875).all())
                self.assertFalse(motion[obj==-1].any())
                for k in range(3):
                    mask = obj==k
                    self.assertTrue((depth[mask]==L.DEPTH[k]).all())
                    if prev is None:
                        self.assertFalse(motion[mask].any())
                        continue
                    y,x = np.nonzero(mask)
                    u,v = motion[mask].astype(np.int32).T
                    same = prev[1][y+v,x+u] == L.DEPTH[k]
                    self.assertTrue(same.any())
                    np.testing.assert_array_equal(colour[y,x][same],prev[0][y+v,x+u][same])
                prev = colour,depth

    def test_paired_light_and_depth(self):
        for e in L.EVENTS:
            bits = L.layers(e)
            for t in range(L.LENGTH):
                flare,shadow = (L.planes(s+"/"+e,t) for s in L.SURFACES)
                for a,b in zip(flare[1:],shadow[1:],strict=True):
                    np.testing.assert_array_equal(a,b)
                active = L.light(L.tick(e,t)) > 0
                self.assertFalse(active[:,330:].any())
                expected = active & (bits[t]==0)
                np.testing.assert_array_equal((flare[0]!=shadow[0]).any(-1),expected)
                for s,scene in zip(L.SURFACES,(flare,shadow),strict=True):
                    wall,mv,z = L.planes(s+"/"+e,t,False)
                    self.assertFalse(mv.any())
                    self.assertTrue((z==.875).all())
                    np.testing.assert_array_equal((scene[0]!=wall).any(-1),bits[t]!=0)
                    self.assertTrue((wall[...,3]==255).all())
        with self.assertRaises(ValueError):
            L.planes("flare/fps60",20)

    def test_detail_support(self):
        _,line = L.regions()
        self.assertFalse((line[:,1:] & line[:,:-1]).any())
        for case, expected in zip(L.CASES[:2], (4836,2010),strict=True):
            xyz = L.coordinates(case)
            x,y,t = xyz.T
            grid = np.full((L.H,L.W),-1,int)
            grid[y,x] = t
            patches = np.logical_and.reduce([grid[y+v,x+u]==t for v in range(-2,3) for u in range(-2,3)])
            self.assertEqual(int(patches.sum()),expected)
            for axis in ("x","y"):
                sets = L.detail_pairs(case,axis)
                for group, pairs in sets.items():
                    self.assertGreater(len(pairs),0)
                    i,j = pairs.T
                    self.assertTrue((xyz[j]-xyz[i]==[axis=="x",axis=="y",0]).all())
                    if group=="line":
                        self.assertTrue((line[y[i],x[i]] ^ line[y[j],x[j]]).all())
                    if group=="dark":
                        self.assertTrue(((x[i]<138) & (x[j]<138)).all())


if __name__ == "__main__":
    unittest.main()

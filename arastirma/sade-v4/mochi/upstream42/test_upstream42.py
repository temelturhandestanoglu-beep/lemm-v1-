"""Tiny deterministic tests. No device, image or trained model needed."""
import json
import math
import unittest
import build42 as b
import study42 as s


class Study(unittest.TestCase):
    def test_gate(self):
        for level in range(1,7):
            for method in s.METHODS:
                self.assertEqual(s.gate(method,-1.,0.,level),0.)
                self.assertEqual(s.gate(method,.5,.5,level),1.)
                self.assertAlmostEqual(s.gate(method,.65,.5,level),s.gate(method,.5,.65,level))
            self.assertEqual(s.gate("gauss42",0.,.2,level),1.)
            self.assertEqual(s.gate("spar",.625,.5,level),0.)
            self.assertAlmostEqual(s.gate("gauss42",.5*math.exp(.03*level),.5,level),math.exp(-.5))
        with self.assertRaises(ValueError):
            s.gate("gauss42",.5,.5,0)

    def test_spline(self):
        self.assertEqual(list(s.axis(1.,3,1,True)),[(0,.125),(1,.75),(2,.125)])
        for k in range(-16,272):
            x=k/32
            for pitch,spline in ((1,True),(1,False),(2,False),(4,False)):
                taps=list(s.axis(x,9,pitch,spline))
                self.assertTrue(all(0<=j<9 and j%pitch==0 and a>=0. for j,a in taps))
                self.assertAlmostEqual(sum(a for j,a in taps),1.)
                if 1<=x<=7:
                    self.assertAlmostEqual(sum(j*a for j,a in taps),x)

    def test_guidance(self):
        g=[[(.2,1.,.5),(.7,1.,.9)]]
        (v,a),(_,p)=s.sample("spar",g,.9,0.,.5)
        self.assertAlmostEqual(a,.4)
        self.assertAlmostEqual(v,.08)
        self.assertEqual(p,1.)
        for name in s.METHODS:
            y,pitch=s.top(name,[[(.7,1.,.9)]],0.,0.,.5)
            self.assertAlmostEqual(y,.7)
            if name=="expand42":
                self.assertEqual(pitch,4)
            self.assertEqual(s.top(name,[[(.8,0.,-1.)]],.5,0.)[0],0.)
        for pos in (.1,.45,.701):
            self.assertEqual(s.top("gauss42",g,pos,0.),s.top("spar",g,pos,0.))

    def test_expand(self):
        # At index 1, the pitch-2 lattice observes only index 0 and 2.
        grid=[[(1.,1.,.1),(-1.,1/32,.1),(1.,1.,.1)]]
        self.assertEqual(s.top("expand42",grid,1.,0.),(0.,2))
        grid[0][1]=(-1.,1/16,.1)
        self.assertEqual(s.top("expand42",grid,1.,0.),(-1.,1))
        self.assertEqual(s.top("spar",grid,1.,0.),(-1.,1))

    def test_tradeoffs(self):
        r=s.reach_experiment()
        self.assertEqual(r["corners"]["spar"]["zero"],16*16)
        self.assertEqual(r["corners"]["expand42"]["zero"],0)
        self.assertEqual(r["thin_hole"]["expand42"]["furthest"]["1"],400)
        a=s.spline_experiment()
        self.assertLess(a["spline42"]["noise_rmse"],a["spar"]["noise_rmse"])
        self.assertGreater(a["spline42"]["cosine_rmse"],a["spar"]["cosine_rmse"])

    def test_source_rejection(self):
        for method in s.METHODS:
            with self.assertRaises(ValueError):
                b.variant(method,"not the required input")

    def test_records(self):
        data=json.loads(s.OUTPUT.read_text())
        self.assertEqual(data["sources"]["verified_files"],39)
        for key,sha in data["inputs"].items():
            self.assertEqual(sha,b.digest(b.D/key))
        self.assertEqual(data["depth"],s.depth_experiment())
        self.assertEqual(data["spline"],s.spline_experiment())
        self.assertEqual(data["reach"],s.reach_experiment())
        self.assertEqual(data["sources"]["pins"],b.digest(b.D/"pins.json"))
        for key,sha in data["sources"]["local"].items():
            self.assertEqual(sha,b.digest(b.ROOT/"third_party/mochizuki"/key))
        build=json.loads((b.D/"build.json").read_text())
        for key,sha in build["files"].items():
            self.assertEqual(sha,b.digest(b.D/key))
        self.assertEqual(build["base"],b.SPAR)
        pairs=json.loads((b.D/"pairs42.json").read_text())
        self.assertEqual(set(pairs),set(b.VARIANTS))
        for name,row in pairs.items():
            self.assertEqual(row,dict(path="upstream42/"+name,strength="3",
                                      bindings=build["methods"][name]["bindings"]))

    @unittest.skipUnless(b.SOURCE.is_file() and b.PATH.exists(),"Local build tree required")
    def test_shaders(self):
        base=b.SOURCE.read_text()
        for key in ("build.json","pairs42.json"):
            self.assertEqual(b.digest(b.D/key),b.digest(b.PATH/key))
        build=json.loads((b.D/"build.json").read_text())
        for name in b.VARIANTS:
            m=build["methods"][name]
            variant=b.variant(name,base)
            suffix="    level_both(DP5,"
            self.assertEqual(variant.split(suffix)[1],base.split(suffix)[1])
            self.assertEqual(variant,(b.PATH/name/"v.comp").read_text())
            self.assertEqual(b.digest(b.PATH/name/"v.comp"),m["source"])
            self.assertEqual(b.digest(b.PATH/(name+".spv")),m["probe"])
            for k in b.NAMES:
                self.assertEqual(b.digest(b.PATH/name/k),m["bindings"][k])


if __name__=="__main__":
    unittest.main()

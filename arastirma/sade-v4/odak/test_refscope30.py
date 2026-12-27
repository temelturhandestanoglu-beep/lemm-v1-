"""Düğüm hesabını doğrudan dönüştürülen, yönden bağımsız üretilmiş örnekle karşılaştır."""
import json
import unittest
import refscope30 as f
from refscope30 import np


def shifted(t,x,y):
    # Doğrudan piksel koordinatı, taban ve üst komşu. knots yordamını kullanmaz.
    yy,xx = np.indices((t.shape[1]-2,t.shape[2]-2),dtype=np.float64)
    yy += 1+y
    xx += 1+x
    i,j = np.floor(yy).astype(int),np.floor(xx).astype(int)
    fy,fx = (yy-i)[...,None],(xx-j)[...,None]
    return ((1-fy)*((1-fx)*t[:,i,j]+fx*t[:,i,j+1])+
            fy*((1-fx)*t[:,i+1,j]+fx*t[:,i+1,j+1]))


def measure(err,key):
    u = err.astype(float)
    if key=="rgb":
        return (u*u).mean((1,2,3))
    if key=="colour":
        d = u[...,[0,2]]-u[...,1:2]
        return (d*d).mean((1,2,3))
    y = (u[...,0]+2*u[...,1]+u[...,2])/4
    if key=="light":
        return (y*y).mean((1,2))
    return sum((np.diff(y,axis=k)**2).sum((1,2)) for k in (1,2))/(
             (y.shape[1]-1)*y.shape[2]+(y.shape[2]-1)*y.shape[1])


class TestBounds(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(3001)
        self.a,self.b = rng.integers(0,256,(2,5,6,8,3),dtype=np.int32)
        self.t = rng.integers(0,256,(5,8,10,3),dtype=np.int32)

    def test_offsets(self):
        for k in f.FIELDS:
            rec = f.scores(self.a,self.b,self.t,k)
            for d in (2,4):
                grid = f.knots(rec["nodes"],d)/(d*d*rec["den"])
                for j,(x,y) in enumerate(f.NODES):
                    target = shifted(self.t,x/d,y/d)
                    actual = measure(self.b-target,k)-measure(self.a-target,k)
                    np.testing.assert_allclose(actual,grid[:,j],atol=1.e-9,rtol=0.)

    def test_interior_and_round(self):
        rng = np.random.default_rng(3002)
        for k in f.FIELDS:
            rec = f.scores(self.a,self.b,self.t,k)
            r = np.asarray(rec["rounding"])/rec["den"]
            for d in (2,4):
                grid = f.knots(rec["nodes"],d)/(d*d*rec["den"])
                for x,y in rng.uniform(-1/d,1/d,(11,2)):
                    z = shifted(self.t,x,y)
                    for t,extra in ((z,0.),(np.rint(z),r)):
                        v = measure(self.b-t,k)-measure(self.a-t,k)
                        self.assertTrue(np.all(v>=grid.min(1)-extra-1.e-9))
                        self.assertTrue(np.all(v<=grid.max(1)+extra+1.e-9))

    def test_sharp_channel_bound(self):
        for k in f.FIELDS:
            rec = f.scores(self.a,self.b,self.t,k)
            center = np.array(rec["nodes"])[:,4]/rec["den"]
            normal = f.adjoint_product(self.b-self.a,k)
            z = f.window(self.t)-0.5*np.sign(normal)
            direct = measure(self.b-z,k)-measure(self.a-z,k)
            np.testing.assert_allclose(direct,center+np.array(rec["rounding"])/rec["den"],atol=1.e-9,rtol=0.)

    def test_flat(self):
        a = np.ones_like(self.a)*255
        t = np.zeros_like(self.t)
        row = f.scores(a,a,t,"rgb")
        self.assertEqual(f.counts(row,list(range(len(a))),2)["tie_possible_only"],len(a))
        row = f.scores(a,a*0,t,"rgb")
        self.assertEqual(f.summary(row,list(range(len(a))))["half"]["rounded_cert_A3"],len(a))
        with self.assertRaises(ValueError):
            f.scores(a,a,t[:,:-1],"rgb")

    def test_direction(self):
        x = np.zeros_like(self.t)
        x[...,2,4,0] = 1
        self.assertTrue(np.all(f.window(x,1,0)[:,1,2,0]==1))
        self.assertTrue(np.all(f.window(x,0,1)[:,0,3,0]==1))

    def test_tile_address(self):
        yy,xx = np.indices((978,1920),dtype=np.uint16)
        src = np.stack((yy%256,xx%256,xx//256),axis=2).astype("u1")
        z = f.window(f.crop(src))
        self.assertEqual(z.shape,(96,108,108,3))
        for i,t in enumerate(f.IDS):
            y,x = 120*(t//16)+6,120*(t%16)+6
            np.testing.assert_array_equal(z[i],src[y:y+108,x:x+108])


class TestRecord(unittest.TestCase):
    def test_detail_transition(self):
        """N3 ayrıntısı için ilk ortak işaret dönüşünü iki rasyonel yarıçapla sıkıştır."""
        doc = json.loads(f.OUT.read_bytes())
        rows = [v for s in f.STYLES for v in doc["raw"][s]["N3"]["detail"]["nodes"]]
        nodes = dict(zip(map(tuple,doc["nodes"]),zip(*rows),strict=True))
        center = nodes[0,0]

        def corner(i,j,k,n=10000):
            return [(n-k)**2*c + k*(n-k)*(x+y) + k*k*b
                    for c,x,y,b in zip(center,nodes[i,0],nodes[0,j],nodes[i,j],strict=True)]

        self.assertTrue(all(sum(corner(i,j,1243))<0 for i,j in nodes))
        self.assertGreater(sum(corner(-1,1,1244)),0)
        quarter = corner(-1,1,2500)
        self.assertEqual(sum(v*c<0 for v,c in zip(quarter,center,strict=True)),177)
        self.assertEqual(sum(v>0 for v in quarter),201)

    def test_recalculate(self):
        doc = json.loads(f.OUT.read_bytes())
        self.assertEqual(doc["ids"],f.IDS)
        self.assertEqual(doc["source"],f.sha((f.D/"refscope30.py").read_bytes()))
        self.assertEqual(doc["pins"],f.sha(f.PINS.read_bytes()))
        pins = json.loads(f.PINS.read_text())
        self.assertEqual({k:v["sha256"] for k,v in doc["files"].items()},
                         {k:v for k,v in pins.items() if k.endswith(".jpg")})
        measured = f.aggregate(doc["raw"])
        self.assertEqual(measured,(doc["overall"],doc["styles"]))
        for t in f.TARGETS:
            for m in f.FIELDS:
                row = doc["overall"][t][m]
                self.assertEqual(row["n"],288)
                self.assertEqual(row["A2"]+row["A3"]+row["ties"],288)
                self.assertAlmostEqual(row["rms_A3"]**2-row["rms_A2"]**2,row["gap"],places=9)
                self.assertGreaterEqual(row["half"]["reversible"],row["quarter"]["reversible"])
                for key in f.RADII:
                    b = row[key]
                    self.assertEqual(b["A2_to_A3"]+b["A3_to_A2"]+b["zero_to_either"],b["reversible"])
                    self.assertLessEqual(b["independent"][0],b["common"]["min"]["gap"])
                    self.assertGreaterEqual(b["independent"][1],b["common"]["max"]["gap"])


if __name__=="__main__":
    unittest.main()

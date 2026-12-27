"""Independent checks of the Q bound, stage accounting and source selection."""
import unittest
import numpy as np
import crossstep as cs


class CrossStep(unittest.TestCase):
    def test_selected(self):
        weights,ids = cs.final()
        self.assertEqual(tuple(ids),(*cs.leaf.TRIALS,"b/many/free/first"))
        source = cs.read("crossleaf")["trials"]
        for k,info in ids.items():
            rows = source[k.removesuffix("/first")]["history"]
            i = 0 if k.endswith("/first") else len(rows)-1
            self.assertEqual(info["iteration"],i)
            np.testing.assert_array_equal(rows[i]["weights"],weights[k])
            self.assertFalse(info["passed"])
        self.assertFalse(np.array_equal(weights["b/many/free"],weights["b/many/free/first"]))

    def test_bound(self):
        x,p,q = np.random.default_rng(289).uniform(.01,.99,(3,256,3))
        m = cs.leaf.brightness(x,p)
        ws,_ = cs.final()
        def trial(z):
            return np.stack([z+cs.leaf.raw(m,cs.leaf.channels(x,p,z,k.removesuffix("/first")),ws[k])
                             for k in cs.MODELS],axis=1)
        base = trial(q)
        for axis in range(3):
            for sign in (-1,1):
                d = 255.*(trial(q+sign*np.eye(3)[axis]/255.)-base)
                b = cs.bound(d,axis,sign)
                self.assertTrue(np.all(np.array(b["pair_peak"])<=1.+cs.EPS))
                d[0,0,axis] = .5
                with self.assertRaises(AssertionError):
                    cs.bound(d,axis,sign)

    def test_encoding(self):
        y = np.array([[.5,1.,0.],[3.5/255.,4.5/255.,.5]])
        r = cs.stages(y,y,y)
        np.testing.assert_array_equal(r[:,4],[[128,255,0],[3,5,128]])
        d = cs.steps(np.array([[2.,2.,2.],[1.,-1.,0.],[0.,1.,0.]]))
        np.testing.assert_array_equal(d["rgb"],[2.,1.,1.])
        np.testing.assert_array_equal(d["colour"],[0.,2.,1.])

    def test_transitions(self):
        z = np.array([[2.,1.,1.,2.,2.],[0.,2.,2.,1.,0.],
                      [1.,1.,1.,1.,2.],[0.,0.,0.,0.,9.]])[:,None,:]
        row = cs.tally(z,np.arange(4)!=3)
        self.assertEqual(row["over"],[[1,1,1,1,2]])
        self.assertEqual(row["added"],[[1,0,1,1]])
        self.assertEqual(row["gone"],[[1,0,1,0]])
        self.assertEqual(row["first_stored"],[[1,0,0,0,1]])
        self.assertEqual(row["final_after_carrier"],[2])
        self.assertEqual(row["worst"][0][4],[0,0,-1])

    def test_record(self):
        doc = cs.read("crossstep")
        cs.verify(doc)
        for tag,metrics in doc["results"].items():
            for key,row in metrics.items():
                a,b = row["all"],row["stable"]
                self.assertTrue(np.all(np.array(a["over"])>=b["over"]))
                self.assertTrue(np.all(np.array(a["peak"])>=b["peak"]))
                for r in (a,b):
                    n,axis,sign = np.moveaxis(np.asarray(r["worst"]),-1,0)
                    self.assertTrue(((n>=0)&(n<cs.bank.N)).all())
                    self.assertTrue(((axis>=0)&(axis<3)).all() and np.isin(sign,(-1,1)).all())
                    self.assertTrue(np.all(np.array(r["over"])<=r["n"]))
                    if tag=="Q":
                        self.assertLessEqual(np.max(np.asarray(r["peak"])[2:,0]),1.+cs.EPS)

    def test_q_witnesses(self):
        doc = cs.read("crossstep")["results"]["Q"]
        raw = cs.bank.samples()
        weights,_ = cs.final()
        pts = []
        expected = []
        for name,metrics in doc.items():
            for subset in ("all","stable"):
                row = metrics[subset]
                for i,stages in enumerate(row["worst"]):
                    for j,(n,axis,sign) in enumerate(stages):
                        pts.append(raw[n])
                        expected.append((name,subset,i,j,axis,sign,row["peak"][i][j]))
        a = np.stack(pts)
        b = a.copy()
        for j,(_,_,_,_,axis,sign,_) in enumerate(expected):
            b[j,2,1,1,axis] += 4*sign
        y,v = cs.evaluate(a,weights)
        z,w = cs.evaluate(b,weights)
        values,ref = cs.steps(z-y),cs.steps(w-v)
        for j,(key,subset,m,k,_,_,peak) in enumerate(expected):
            self.assertAlmostEqual(values[key][j,m,k],peak,places=9)
            if subset=="stable":
                self.assertEqual(ref[key][j],0)


if __name__=="__main__":
    unittest.main()

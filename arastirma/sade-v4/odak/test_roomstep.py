"""Direct checks of Crossroom scope, Q changes and event transitions."""
import unittest
import numpy as np
import roomstep as s


class RoomStep(unittest.TestCase):
    def test_names(self):
        weights,meta = s.final()
        src = s.read("crossroom")["trials"]
        self.assertEqual(s.NEW,("base/b","base/t","x/b","x/t","splitx/b","splitx/t"))
        self.assertEqual([k for k,v in meta.items() if v["passed"]],["x/b","splitx/b","splitx/t"])
        for k in s.NEW:
            np.testing.assert_array_equal(weights[k],src[k]["history"][-1]["weights"])

    def test_bound(self):
        ws,_ = s.final()
        rng = np.random.default_rng(1828)
        x,p,q = rng.uniform(.01,.99,(3,250,3))
        m = s.room.design(x,p)
        def trial(u):
            return np.stack([u+(m@ws[k][:69])[:,None]+s.room.chroma(x,p,u,k)@ws[k][69:]
                             for k in s.NEW],axis=1)
        start = trial(q)
        for i in range(3):
            for sign in (-1,1):
                z = (trial(q+np.eye(3)[i]*sign/255.)-start)*255.
                s.prior.bound(z,i,sign)
                z[0,0,i] = 0.
                with self.assertRaises(AssertionError):
                    s.prior.bound(z,i,sign)

    def test_added_and_gone(self):
        z = np.zeros((4,len(s.NAMES),len(s.STAGES)))
        z[:2,:4] = 2.
        z[1:,4:] = 2.
        r = s.differences(z,np.arange(4)<3)
        for name in s.BASE:
            for field in ("added","gone","kept"):
                np.testing.assert_array_equal(r[name][field],np.ones((6,5)))

    def test_record(self):
        doc = s.read("roomstep")
        s.verify(doc)
        for tag,r in doc["results"].items():
            for kind in ("colour","rgb"):
                a,b = r[kind]["all"],r[kind]["stable"]
                for field in ("peak","over"):
                    self.assertTrue((np.array(a[field])>=b[field]).all())
                for ref in s.BASE:
                    for field in ("added","gone","kept"):
                        x = np.array(a["changes"][ref][field])
                        y = np.array(b["changes"][ref][field])
                        self.assertTrue((x>=y).all() and (y>=0).all())
                if tag=="Q":
                    self.assertFalse(np.asarray(a["over"])[len(s.BASE):,0].any())

    def test_addresses(self):
        data = s.read("roomstep")["results"]
        bank = s.bank.samples()
        weights,_ = s.final()
        before,after,expected = [],[],[]
        for tag,r in data.items():
            for kind in ("rgb","colour"):
                for subset in ("all","stable"):
                    row = r[kind][subset]
                    for i in range(len(s.BASE),len(s.NAMES)):
                        for j,(p,a,b) in enumerate(row["worst"][i]):
                            u = bank[p].copy()
                            u[1:,1,1,a] += 4*b*np.array(s.bank.CASES[tag])
                            before.append(bank[p])
                            after.append(u)
                            expected.append((i,j,kind,subset,row["peak"][i][j]))
        x,p = s.evaluate(np.stack(before),weights)
        y,q = s.evaluate(np.stack(after),weights)
        z,v = s.prior.steps(y-x),s.prior.steps(q-p)
        for n,(i,j,kind,subset,peak) in enumerate(expected):
            self.assertAlmostEqual(z[kind][n,i,j],peak,places=9)
            if subset=="stable":
                self.assertEqual(v[kind][n],0)


if __name__=="__main__":
    unittest.main()

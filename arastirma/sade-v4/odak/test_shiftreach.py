"""Küçük tamsayı kutularıyla tam sayım ve gösterim tanıkları."""
from itertools import product
import unittest
import shiftreach as r
import numpy as np


class TestReach(unittest.TestCase):
    def test_brute(self):
        rng=np.random.default_rng(4429)
        def rows():
            lo=rng.integers(0,10,(120,3))
            hi=lo+rng.integers(0,4,(120,3))
            c=lo+rng.integers(-3,5,(120,3))
            return c,lo,hi
        def brute(box):
            c,lo,hi=box
            x=np.array(list(product(*(range(l,h+1)for l,h in zip(lo,hi,strict=True)))))
            err=np.square(r.cell.opp(x)-r.cell.opp(c)).sum(1)
            return x[err==0],x[err==err.min()],err.min()
        a,b=rows(),rows()
        # Bilinen bir çözümü olan örnekler de ekle.
        a[0][:30]=a[1][:30]
        b[0][:30]=b[1][:30]=a[1][:30]+1
        b[2][:30]=b[1][:30]+2
        both,safe,u,v=r.joint(a,b)
        self.assertTrue(safe[:30].all())
        one,two,loss=r.nearest(*a)
        for k in range(len(both)):
            x,c,e=brute([z[k]for z in a])
            y,_,_=brute([z[k]for z in b])
            self.assertEqual(e,loss[k])
            expected={tuple(row)for row in r.cell.opp(c)}
            self.assertEqual(expected,{tuple(r.cell.opp(z[k]))for z in (one,two)})
            self.assertEqual(both[k],bool(len(x)and len(y)))
            self.assertEqual(safe[k],any(np.max(abs(i-j))<=1 for i,j in product(x,y)))
            if safe[k]:
                self.assertTrue((x==u[k]).all(1).any()and(y==v[k]).all(1).any())
                self.assertLessEqual(max(abs(u[k]-v[k])),1)

    def test_counterexamples(self):
        c=np.zeros((1,3),int)
        bad=np.array([[2,0,0]])
        left=(c,c,c)
        only=(c,bad,bad)
        far=(c,c+2,c+2)
        self.assertFalse(r.joint(left,only)[0][0])
        self.assertTrue(r.joint(left,far)[0][0])
        self.assertFalse(r.joint(left,far)[1][0])
        self.assertTrue(r.joint(left,(c,c+1,c+2))[1][0])

    def test_encoding(self):
        q=np.random.default_rng(1009).uniform(0.,1.,(128,3))
        lo,hi=r.cell.bounds(q)
        low,high=q+lo,q+hi
        t=np.arange(256)[:,None,None]
        legal=(r.cell.encode(low)<=t)&(t<=r.cell.encode(high))
        got=r.cell.encode(np.clip(t/255.,low,high))
        np.testing.assert_array_equal(legal,got==t)

    def test_examples(self):
        d=r.read("shiftreach")
        for data in d["results"].values():
            for rec in data.values():
                for case,z in rec["examples"].items():
                    if "alternative"not in z:
                        self.assertIn(case,("target_lost_forced","exact_conflict"))
                        continue
                    a,b=np.array(z["alternative"])
                    self.assertLessEqual(max(abs(a-b)),1)
                    for k,w in (("before",a),("after",b)):
                        ref=z[k]
                        self.assertTrue(((ref["lo"]<=w)&(w<=ref["hi"])).all())
                        cost=lambda x:np.square(r.cell.opp(x)-r.cell.opp(np.array(ref["c"]))).sum()
                        self.assertEqual(cost(w),cost(np.array(ref["actual"])))
                        if case=="exact_safe":self.assertEqual(cost(w),0)


if __name__=="__main__":unittest.main()

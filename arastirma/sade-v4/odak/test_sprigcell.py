import unittest
import numpy as np
import sprigcell as s
import cell

class Phase(unittest.TestCase):
    def test_fixed(self):
        rng=np.random.default_rng(301)
        q=np.vstack([np.eye(3),rng.integers(0,1021,(128,3))/1020.])
        for rule in s.RULES:
            y,k,d=s.store(q,np.zeros_like(q),q,rule)
            np.testing.assert_array_equal(q,y)
            np.testing.assert_array_equal(k,cell.encode(y))

    def test_box(self):
        rng=np.random.default_rng(212)
        q=rng.integers(0,1021,(512,3))/1020.
        e=rng.normal(size=q.shape)/32.
        z=q+s.protect(q,e+rng.normal(size=(len(q),1))*.04)
        for rule in s.RULES:
            y,k,d=s.store(q,e,z,rule)
            lo,hi=cell.bounds(q)
            self.assertTrue(np.all((q+lo<=y)&(y<=q+hi)))
            np.testing.assert_array_equal(cell.encode(y),k)
            np.testing.assert_array_equal(y[cell.encode(z)==k],z[cell.encode(z)==k])

    def test_all_steps(self):
        p=np.linspace(-.3,.3,1025)[:,None]
        q=np.linspace(.2,.8,1025)[:,None]
        for k in s.RULES:
            for d,f in ((1,0),(0,1),(1,-1)):
                a=s.code(q,p,k)
                b=s.code(q+f/255.,p+d*.617/255.,k)
                self.assertLessEqual(np.max(abs(b-a)),1)

if __name__=='__main__':unittest.main()

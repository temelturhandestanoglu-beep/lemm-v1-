import unittest
import numpy as np
import gladejac as j

class ExactStep(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q,self.p1=np.random.default_rng(711).random((4,1001,3))

    def test_swap(self):
        for key in j.m.W:
            x,p,q=self.x,self.p,self.q
            a=j.components(key,x,p,q)
            b=j.components(key,x,x+(q-p),q)
            np.testing.assert_allclose(a[0],b[0],rtol=0.,atol=1.e-14)
            np.testing.assert_allclose(a[1],-b[1],rtol=0.,atol=1.e-14)
            np.testing.assert_allclose(a[2],b[2],rtol=0.,atol=1.e-14)

    def test_exact(self):
        for key in j.m.W:
            a,b=[j.components(key,self.x,p,self.q) for p in (self.p,self.p1)]
            ref=[j.m.centres(self.x,p,self.q)[key] for p in (self.p,self.p1)]
            terms=j.terms(a,b)
            np.testing.assert_allclose(j.opp(sum(terms)),j.opp(ref[1]-ref[0]),atol=2.e-14,rtol=0.)
            for x,y in zip(terms,j.terms(b,a),strict=True):
                np.testing.assert_allclose(x,-y,atol=1.e-15,rtol=0.)

    def test_no_change(self):
        for key in j.m.W:
            a=j.components(key,self.x,self.p,self.q)
            for row in j.terms(a,a):np.testing.assert_array_equal(row,np.zeros_like(self.x))

if __name__=='__main__':unittest.main()

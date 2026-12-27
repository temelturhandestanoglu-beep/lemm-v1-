import unittest
import numpy as np
import arborstep as z

class Response(unittest.TestCase):
    def test_decision_cell(self):
        x=np.array([[.49,.51,.49]])/255.
        y=np.array([[.51,.49,.51]])/255.
        v=z.measure(x,x,x[:,None,:],y[:,None,:])
        self.assertLess(v[2].item(),1.)
        self.assertEqual(v[3].item(),2)

    def test_endpoints(self):
        for law in z.a.MODES:
            for x in (np.eye(3),np.zeros((2,3)),np.ones((3,3))):
                y=z.predict(x,x,x,law,[np.ones(19)])
                np.testing.assert_array_equal(y,x[:,None,:])

    def test_unchanged(self):
        x,p,q=np.random.default_rng(911).random((3,128,3))
        k=np.zeros(19)
        k[0]=.0125
        for mode in z.a.MODES:
            y=z.predict(x,p,q,mode,[k,k])
            np.testing.assert_array_equal(y[:,0],y[:,1])
            d=z.a.gf.opp(y[:,0])-z.a.gf.opp(q)
            self.assertLess(abs(d).max(),1.e-12)
if __name__=='__main__':unittest.main()

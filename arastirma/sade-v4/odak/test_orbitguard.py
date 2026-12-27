import unittest
import numpy as np
import orbitguard as g

class Limits(unittest.TestCase):
    def test_envelope(self):
        e=np.array([[2.,-4.,1.],[1.,-1.,-1.]])
        r=g.update(np.array([0.,1.,2.]),e)
        np.testing.assert_allclose(r,[0,3,2])
        np.testing.assert_array_equal(g.update(r,e*.5),r)

    def test_slack(self):
        e=np.full((7,15),-1.e-16)
        self.assertTrue(g.admit(True,e))
        e[2,9]=0.
        self.assertFalse(g.admit(True,e))
        self.assertFalse(g.admit(False,e-1.))

    def test_ridge(self):
        H=np.eye(25)[None]
        H[0,-1,-1]=-1.
        F=np.eye(25)
        F[-1,0]=F[0,-1]=-2.
        F[-1,-1]=4.
        w,state=g.solve(H,F,np.zeros(24),np.zeros(1))
        self.assertTrue(state['ok'])
        self.assertAlmostEqual(w[0],np.sqrt(1-g.RESERVE),delta=1./8192.)
        self.assertLess(np.linalg.norm(w[1:]),1.e-10)

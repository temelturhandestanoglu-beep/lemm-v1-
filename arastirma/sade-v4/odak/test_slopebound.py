import unittest
import numpy as np
import slopebound as s

class Limit(unittest.TestCase):
    def test_displacement(self):
        # Test the rows independently of the two examples from the fit.
        samples=np.random.default_rng(789).integers(1,255,size=(3,64,3))/255.
        x,p,q=samples
        w=np.random.default_rng(16).normal(size=22)
        for c in range(3):
            minus=q-np.eye(3)[c]/255.
            a,b=s.free(x,p,q,w),s.free(x,p,minus,w)
            g=s.line(x,p,q,c)@w
            diff=255.*(a-b)
            np.testing.assert_allclose(diff,g[:,None]+np.eye(3)[c],atol=1.e-10,rtol=0.)

    def test_certificate(self):
        d=s.derive()
        self.assertTrue(.103<d['bound']<.104)
        self.assertEqual(d['count'],23)
        self.assertEqual(d['cases'][0]['style'],'cinematic')
        self.assertLess(max(x['raw'] for x in d['cases']),2.)

    def test_counterfeits(self):
        M,_=s.forms()
        for u in ([-1]+s.UNITS[1:],[0]*len(M),s.UNITS[:-1]):
            with self.assertRaises(AssertionError):s.exact(M,u,1,10)
        with self.assertRaises(AssertionError):s.exact(M,s.UNITS,11,100)
        M[0,0,1]+=1
        with self.assertRaises(AssertionError):s.exact(M,s.UNITS,1,10)

    def test_symmetry(self):
        A=np.array([[2.,.25],[.25,1.]])
        self.assertEqual(len(s.pivots(A.tolist())),2)
        with self.assertRaises(AssertionError):s.pivots([[1,2],[2,1]])

if __name__=='__main__':unittest.main()

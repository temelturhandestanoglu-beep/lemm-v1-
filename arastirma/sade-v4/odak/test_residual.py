import unittest
import numpy as np
import residualmodel as rm
import echomodel as em

class Residual(unittest.TestCase):
    def test_zero(self):
        r=np.random.default_rng(2975)
        x,p,q=r.random((3,128,3))
        for slot in (0,1):
            y=em.pic(x,p,q,slot=slot)['bridge']
            out=rm.pic(x,p,q,slot=slot)
            self.assertEqual(list(out),['flux','orient','split','equal'])
            for v in out.values():np.testing.assert_array_equal(v,y)
    def test_direction(self):
        u=np.array([[.5,1.,.25]])/255.
        v=np.array([[.25,.75,.4]])/255.
        z=rm.features(u,v)
        self.assertEqual(len(z),4)
        for a,b in zip(z,rm.features(-u,-v),strict=True):np.testing.assert_array_equal(a,-b)
        for f in rm.features(u*0,v):self.assertEqual(abs(f).max(),0)
    def test_unknown(self):
        x,p,q=np.random.default_rng(1).random((3,12,9,3))
        for slot in (0,1):
            for k in [dict(age=1),dict(gap=1)]:
                ref=em.pic(x,p,q,slot=slot,**k)['bridge']
                for v in rm.pic(x,p,q,slot=slot,past=x,**k).values():np.testing.assert_array_equal(v,ref)

if __name__=='__main__':unittest.main()

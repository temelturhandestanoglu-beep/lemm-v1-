import unittest
import numpy as np
import supportfit as fit

class Training(unittest.TestCase):
    def test_exact(self):
        x,f=np.random.default_rng(432).uniform(size=(2,2048,3))
        f=(f-.5)*.07
        truth=np.arange(8)/16.
        b=fit.design(x,f)
        self.assertEqual(b.shape,(*f.shape,8))
        gram=fit.moments(x,f,b@truth)
        np.testing.assert_array_equal(fit.solve(gram),truth)
        self.assertLess(fit.error(gram,truth),1.e-6)
    def test_variance(self):
        for a,b in ((5.,.2),(1.,0.),(0.,.125)):
            e=np.arange(50).astype(float)
            t=a+b*e
            m=fit.varblock(e,t)
            np.testing.assert_allclose(fit.noise(m),[a,b],rtol=0.,atol=1.e-9)
        m=fit.varblock(e,100.-e)
        np.testing.assert_allclose(fit.noise(m),[(100.-e).mean(),0.],rtol=0.,atol=1.e-9)
    def test_leave_out(self):
        x,f,h=np.random.default_rng(345).normal(size=(3,256,3))
        blocks={s:fit.moments(abs(x),f/50,h/50) for s in fit.STYLES}
        before=fit.fold(blocks)
        blocks['natural']=fit.moments(abs(x),f/50,h/25)
        after=fit.fold(blocks)
        self.assertEqual(before['natural'],after['natural'])
        self.assertNotEqual(before['all'],after['all'])

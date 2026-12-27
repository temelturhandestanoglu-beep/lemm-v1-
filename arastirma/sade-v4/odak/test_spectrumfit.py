import unittest
import numpy as np
import spectrumbasis as sb

class Train(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(10391)
        self.x,self.p,self.q=rng.random((3,131,3))
    def test_channels(self):
        x,p,q=self.x,self.p,self.q
        u=sb.matrix(x,p,q)
        v=sb.matrix(x,1.-p,q)
        self.assertEqual(u.shape,(131,3,44))
        np.testing.assert_array_equal(u[...,:32],v[...,:32])
        for a in (u,v):
            np.testing.assert_array_equal(a[:,0,32:],a[:,1,32:])
            np.testing.assert_array_equal(a[:,1,32:],a[:,2,32:])
        self.assertGreater(abs(u-v).max(),0.)
    def test_neutral(self):
        for a in (self.x,self.x*0.,self.x*0.+1.):
            np.testing.assert_array_equal(sb.matrix(a,a,a),0.)
    def test_finite(self):
        for x in (0.,1.,.5):
            for y in (0.,1.,.5):
                u=sb.matrix(self.x*0.+x,self.p,self.q*0.+y)
                self.assertTrue(np.isfinite(u).all())
                self.assertLessEqual(abs(u).max(),3.)
                np.testing.assert_array_equal(u[:,0],u[:,2])
    def test_aspect(self):
        x,p,q=self.x,self.p,self.q
        u=sb.matrix(x[None],p[None],q[None])
        np.testing.assert_array_equal(u[0],sb.matrix(x,p,q))
    def test_predict(self):
        x,p,q=self.x,self.p,self.q
        a=sb.matrix(x,p,q)
        for n in (32,44):
            w=np.linspace(-.8,1.,n)
            np.testing.assert_allclose(sb.predict(sb.signals(x,p,q),w),a[:,:,:n]@w,atol=1.e-14,rtol=0.)
    def test_impossible(self):
        # Positive definite weighted sum of constraints, even after subtracting 0.34.
        # Exact rational arithmetic on the decimal input Gram entries and limits.
        from fractions import Fraction as F
        from summary import read
        doc=read('spectrumfit')
        trial=doc['history']['32']['7.34'][0]
        self.assertFalse(trial['passed'])
        weights=[56,27,0,253,152,0,358,153,0]
        self.assertTrue(all(z>=0 for z in weights))
        M=[[F(0)for j in range(33)]for i in range(33)]
        M[-1][-1]=-F(34,100)
        for k,m in enumerate(weights):
            if not m:continue
            style,idx=divmod(k,3)
            b=doc['blocks'][style]
            col=(44,46)[idx]
            w=F(m if idx==0 else -m,1000)
            for i in range(32):
                for j in range(32):M[i][j]+=w*F(str(b[i][j]))
                M[i][-1]-=w*F(str(b[i][col]))
                M[-1][i]-=w*F(str(b[col][i]))
            limit=F(str(trial['levels'][style][idx]))
            M[-1][-1]+=w*(F(str(b[col][col]))-limit**2)
        self.assertEqual(M,[list(t)for t in zip(*M)])
        while M:
            self.assertGreater(M[0][0],0)
            M=[[r[j]-r[0]*M[0][j]/M[0][0]for j in range(1,len(M))]for r in M[1:]]
    def test_no_relaxation(self):
        import spectrumfit as fit
        from contextlib import redirect_stdout
        import io
        doc=fit.read('spectrumfit')
        with redirect_stdout(io.StringIO()):
            fit.verify(doc)
            doc['history']['44']['7.34'][-1]['final'][0][1]=0.1
            with self.assertRaises(AssertionError):fit.verify(doc)

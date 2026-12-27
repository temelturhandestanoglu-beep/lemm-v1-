import unittest
import numpy as np
import rgbprojection as proj

class TestProjection(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(42412)
        self.q=rng.uniform(size=(4000,3))
        self.d=rng.normal(0.,8./255.,self.q.shape)

    def test_bounds_optimality(self):
        q,d=self.q,self.d
        low,high=proj.bounds(q)
        z=proj.protect(q,d)
        self.assertTrue(np.all(low<=z) and np.all(z<=high))
        residual=z-d
        gradient=residual-residual.mean(-1,keepdims=True)
        # Necessary and sufficient first-order condition for the positive
        # semidefinite quadratic over the box. At the solution, no cheaper corner.
        best=np.where(gradient<0.,high,low)
        self.assertGreaterEqual(float(((best-z)*gradient).sum(-1).min()),-1.e-12)
        inside=np.all((d>=low)&(d<=high),axis=-1)
        np.testing.assert_array_equal(z[inside],d[inside])

    def test_translation(self):
        q,d=self.q,self.d
        def chroma(a):return a[...,::2]-a[...,1:2]
        target=chroma(proj.protect(q,d))
        for shift in (-1.,-.7/255.,0.,2./255.,.5):
            np.testing.assert_allclose(chroma(proj.protect(q,d+shift)),target,atol=1.e-14,rtol=0.)

    def test_clipped(self):
        q=np.array([[0.,.25,.75],[1.,0.,1.],[.2,.01,.8]])
        d=np.array([[-.2,.05,.7],[.3,-.2,.1],[.08,-.9,.12]])
        z=proj.protect(q,d)
        np.testing.assert_array_equal(z[1],0.)
        lo,hi=proj.bounds(q)
        self.assertTrue(np.all((lo<=z)&(z<=hi)))

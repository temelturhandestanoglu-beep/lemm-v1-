import unittest
import numpy as np
import spectrummodel as model
import spectrumbasis as basis
from echomodel import limit

NAMES=('prizm','amber','iris','topaz')
class Model(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(12873)
        self.x,self.p,self.q,self.past=rng.uniform(size=(4,37,19,3))
        self.g=rng.uniform(size=(37,19,1))
    def test_stationary(self):
        for dtype in (np.float32,np.float64):
            x,p,q=(v.astype(dtype) for v in (self.x,self.p,self.q))
            a=model.pic(x,p,q)
            b=model.pic(x,p,q,slot=1)
            self.assertEqual(tuple(a),NAMES)
            for n,k in zip(NAMES,(32,44,32,44)):
                self.assertEqual(a[n].dtype,dtype)
                np.testing.assert_array_equal(a[n],b[n])
                expected=q+limit(q,basis.predict(basis.signals(x,p,q),model.W[k]))
                np.testing.assert_array_equal(a[n],expected)
    def test_glow(self):
        x,p,q=self.x,self.p,self.q
        for slot,f in enumerate((p-x,q-p)):
            for g in (self.g,1.):
                a=model.pic(x,p,q,slot=slot,gap=g,past=self.past,usable=False)
                b=model.pic(x,p,q,slot=slot,gap=g)
                j=np.clip(x+f,0.,1.)
                p1=(1.-g)*p+g*j
                q1=(1.-g)*q+g*np.clip(j+f,0.,1.)
                for n,k in zip(NAMES,(32,44,32,44)):
                    np.testing.assert_array_equal(a[n],b[n])
                    expected=q+limit(q,(q1-q)+basis.matrix(x,p1,q1)[...,:k]@model.W[k])
                    np.testing.assert_allclose(a[n],expected,rtol=0.,atol=1.e-14)
    def test_projection(self):
        x,p,q=self.x,self.p,self.q
        for slot in (0,1):
            a=model.pic(x,p,q,slot=slot,gap=self.g)
            b=model.pic(x,p,q,slot=slot,gap=self.g,past=self.past)
            for n in ('iris','topaz'):
                shift=b[n]-a[n]
                np.testing.assert_allclose(shift-shift[...,1:2],0.,rtol=0.,atol=2.e-16)
                self.assertTrue(np.any(abs(shift)>1.e-5))
    def test_reference_free(self):
        x,p,q=self.x,self.p,self.q
        for trust in (self.g[...,0],1.,0.):
            for slot in (0,1):
                t=(x,p,q,None,slot,None,self.past,trust,0.,None)
                a,b=model.batch(t),model.batch((*t[:3],np.nan,*t[4:]))
                for n in NAMES:
                    np.testing.assert_array_equal(a[n],b[n])
                    self.assertTrue(np.isfinite(a[n]).all() and a[n].min()>=0. and a[n].max()<=1.)
                    self.assertLessEqual(255.*abs(a[n]-q).max(),14.+1.e-12)

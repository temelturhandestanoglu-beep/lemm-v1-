"""Eğitim verisini açmadan renk, ortak yön ve ölçüm denetimleri."""
import unittest
import anchorbound as a
import numpy as np


class AnchorBound(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(12471)
        self.x,self.p,self.q=rng.uniform(.08,.92,(3,400,3))

    def test_basis(self):
        x,p,q=self.x,self.p,self.q
        m=a.features(x,p,q)
        self.assertEqual(m.shape,(len(x),3,38))
        old=a.sensitivity.design(x,p,q)
        np.testing.assert_array_equal(m[...,:22],old[...,1::2])
        np.testing.assert_allclose(m[...,22:].sum(1),0.,atol=1.e-14)
        np.testing.assert_allclose(m[...,22],x-x.mean(1,keepdims=True),atol=1.e-15)
        np.testing.assert_array_equal(m[...,22:37],a.features(x,q,p)[...,22:37])
        np.testing.assert_array_equal(m[...,22:],a.features(x,x,q)[...,22:])

    def test_common_alpha(self):
        x,p,q=self.x,self.p,self.q
        w=np.linspace(-.1,.1,a.SIZE)
        for alpha in (1.,1.125):
            w[-1]=alpha-1.
            y=q+a.features(x,p,q)@w
            other=p+a.features(x,x,p)@w
            np.testing.assert_allclose(a.centred(y-other),alpha*a.centred(q-p),rtol=0.,atol=1.e-14)

    def test_no_change_when_no_x_colour(self):
        x=self.x
        m=a.features(x,x,x)
        for mode in a.MODES:
            w=np.zeros(a.SIZE)
            w[a.ids(0,mode)]=.5
            np.testing.assert_array_equal(m@w,np.zeros_like(x))
            self.assertFalse(any(a.unchanged(x,w).values()))
        w[22]=.1
        self.assertGreater(a.unchanged(x,w)["changed8"],0)
        x=np.full_like(x,.25)
        np.testing.assert_array_equal(a.features(x,x,x)@w,np.zeros_like(x))

    def test_projection_and_order(self):
        x,p,q=self.x,self.p,self.q
        n1=x*.93
        n3=p*.77
        f=a.features(x,p,q).reshape(-1,a.SIZE)
        refs=np.column_stack([(u-q).ravel()for u in (n1,n3,x,p)])
        v=np.column_stack((f,refs))
        b=v.T@v*(255.**2/x.size)
        w=np.linspace(.3,.1,a.SIZE)
        d=(f@w).reshape(x.shape)
        row=a.metrics(d,x,q,n1,n3)
        y=q+a.rgb.protect(q,d)
        np.testing.assert_allclose(row["raw"],a.distances(b,w),rtol=0.,atol=1.e-10)
        np.testing.assert_allclose(row["final"],[np.linalg.norm(y-k)*255./np.sqrt(x.size)
                                                for k in (n3,n1,x,q)],atol=1.e-10,rtol=0.)
        self.assertGreater(row["shifted"],0)

    def test_limits(self):
        self.assertTrue(a.passed([8.,7.46,14.03,1.94],7.46))
        self.assertFalse(a.passed([2.,7.46,14.03,1.94],7.38))
        self.assertFalse(a.passed([2.,7.37,14.02,1.94],7.38))
        self.assertFalse(a.passed([2.,7.37,14.03,1.93],7.38))

    def test_constant_weights(self):
        sol=dict(indices=[0,2,22,a.LAST],weights=[.7,.005,-.3,.134])
        self.assertEqual(np.count_nonzero(a.weights(sol,"exact")),4)
        v=a.weights(sol,"rounded")*8192.
        np.testing.assert_array_equal(v,np.rint(v))
        np.testing.assert_allclose(v[sol["indices"]],np.rint(8192.*np.array(sol["weights"])))


if __name__=="__main__":
    unittest.main()

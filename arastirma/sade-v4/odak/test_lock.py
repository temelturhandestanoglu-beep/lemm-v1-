import unittest
import numpy as np
import lockmodel as m

class Projection(unittest.TestCase):
    def test_identity(self):
        row=np.linspace(0.,1.,511)
        z=np.broadcast_to(row[:,None],(511,3))
        for gap in (0.,.5,1.):
            for y in m.pic(z,z,z,gap=gap).values():np.testing.assert_array_equal(y,z)
    def test_shifts(self):
        r=np.random.default_rng(20168)
        x,p,q,t=r.random((4,1536,3))
        for gap in (0.,.4,.5,.99,1.):
            for s in (0,1):
                a=m.pic(x,p,q,slot=s,gap=gap,past=t)
                b=m.pic(x,t,q,slot=s,gap=gap,past=p)
                for name in ('flint','jasper'):
                    delta=a[name]-b[name]
                    self.assertLess(np.ptp(delta,axis=-1).max(),1.e-13)
    def test_ablation(self):
        r=np.random.default_rng(1155)
        for dtype in (np.float64,np.float32):
            x,p,q,t=r.random((4,2388,3)).astype(dtype)
            lo,hi=m.ops['bounds'](q)
            for s in (0,1):
                gap=np.linspace(0.,1.,len(x))[:,None].astype(dtype)
                v=m.pic(x,p,q,slot=s,past=t,gap=gap)
                self.assertEqual(list(v),['flint','slate','jasper','chert'])
                for name,u in v.items():
                    self.assertEqual(u.dtype,dtype)
                    self.assertTrue(np.isfinite(u).all() and u.min()>=0. and u.max()<=1.)
                    self.assertTrue(np.all((q+lo<=u)&(u<=q+hi)))
                for i,j in (('flint','slate'),('jasper','chert')):
                    self.assertLessEqual(255.*abs(v[i]-v[j]).max(),.06254)
                    self.assertTrue(np.any(v[i]!=v[j]))
    def test_no_temporal_feedback(self):
        x,p,q,t=np.random.default_rng(4224).random((4,319,3))
        for slot in (0,1):
            a=(x,p,q,None,slot,t,t,x[...,1],q[...,0],t[...,:2])
            b=(*a[:3],np.nan,slot,np.nan,*a[6:])
            for l,r in zip(m.batch(a).values(),m.batch(b).values(),strict=True):
                np.testing.assert_array_equal(l,r)

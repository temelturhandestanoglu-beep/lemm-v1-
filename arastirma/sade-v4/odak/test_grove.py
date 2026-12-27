"""Independent invariants for two brightness widths and two chromatic paths."""
import unittest
import numpy as np
import grovemodel as m

class Grove(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q,self.past=np.random.default_rng(71917).random((4,1536,3))

    def test_identity(self):
        x=np.vstack((self.x,np.eye(3),np.ones((1,3)),np.zeros((1,3))))
        for g in (0.,.5,1.):
            for slot in (0,1):
                for y in m.pic(x,x,x,gap=g,slot=slot).values():np.testing.assert_array_equal(y,x)

    def test_features(self):
        import sparsegrey
        x,p,q=self.x,self.p,self.q
        for k,t in m.centres(x,p,q).items():
            ref=sparsegrey.predict(x,p,q,m.plan['ACTIVE'][:k],m.W[k])
            np.testing.assert_allclose(t,ref,atol=2.e-15,rtol=0.)

    def test_ends(self):
        x,p,q=self.x,self.p,self.q
        for slot in (0,1):
            v=m.pic(x,p,q,slot=slot,past=self.past)
            self.assertEqual(list(v),['reed','willow','larch','alder'])
            for a,b in (('reed','willow'),('larch','alder')):np.testing.assert_array_equal(v[a],v[b])
            a,b=p-x,q-p
            f=b if slot else a
            step=np.clip(.4*f,np.maximum(-p,-q)if slot else -q,np.minimum(1.-p,1.-q)if slot else 1.-q)
            v=m.pic(x,p,q,slot=slot,gap=1.,past=self.past)
            lo,hi=m.ops['bounds'](q)
            h=q+step
            for k,z in m.centres(x,p+step if slot else p,h).items():
                ref=q+np.clip((h-q)+z,lo,hi)
                np.testing.assert_allclose(v['willow' if k==8 else 'alder'],ref,atol=1.e-14,rtol=0.)

    def test_colour(self):
        r=np.random.default_rng(34411)
        x,p,q,h=r.uniform(.38,.62,size=(4,512,3))
        for g in (.01,.5,.75,.999):
            y=m.pic(x,p,q,gap=g)
            z=m.pic(x,h,q,gap=g)
            for a,b in [('reed','willow'),('larch','alder')]:
                self.assertLess(np.ptp(y[a]-z[a],axis=1).max(),1.e-13)
                self.assertGreater(np.ptp(y[b]-z[b],axis=1).max(),1.e-6)

    def test_no_feedback(self):
        x,p,q,t=self.x,self.p,self.q,self.past
        for slot in (0,1):
            a=(x,p,q,None,slot,t,t,x[...,1],q[...,0],t[...,:2])
            b=(*a[:3],np.nan,slot,np.nan,*a[6:])
            for l,r in zip(m.batch(a).values(),m.batch(b).values(),strict=True):np.testing.assert_array_equal(l,r)
            first=m.pic(x,p,q,slot=slot,past=t,gap=.35,usable=False)
            second=m.pic(x,p,q,slot=slot,past=1.-t,gap=.35,usable=False)
            for n in first:np.testing.assert_array_equal(first[n],second[n])

    def test_mixed(self):
        for dtype in (np.float32,np.float64):
            x,p,q,t=[a.astype(dtype)for a in (self.x,self.p,self.q,self.past)]
            lo,hi=m.ops['bounds'](q)
            for slot in (0,1):
                gap=np.tile(np.array([0.,.125,.5,1.],dtype=dtype),384)[:,None]
                v=m.pic(x,p,q,slot=slot,past=t,gap=gap)
                for n,y in v.items():
                    self.assertEqual(y.dtype,dtype)
                    self.assertTrue(np.all((q+lo<=y)&(y<=q+hi)))
                    self.assertTrue(np.all(np.isfinite(y)))
                    for j in range(4):
                        u=m.pic(x[j::4],p[j::4],q[j::4],slot=slot,past=t[j::4],gap=gap[j,0])
                        np.testing.assert_array_equal(u[n],y[j::4])

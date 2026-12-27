import unittest
import numpy as np
import glademodel as m

class Glade(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q,self.past=np.random.default_rng(22818).random((4,1792,3))

    def test_identity(self):
        x=np.vstack((self.x,np.eye(3),np.ones((1,3)),np.zeros((1,3))))
        for g in (0.,.5,1.):
            for slot in (0,1):
                for y in m.pic(x,x,x,gap=g,age=1.,slot=slot).values():np.testing.assert_array_equal(y,x)

    def test_features(self):
        import crownfit as c,gladepair as gp
        x,p,q=self.x,self.p,self.q
        mat=c.sg.scalar(x,p,q)
        z=np.column_stack([mat[k]for k in c.groveplan.ACTIVE])
        for key,out in m.centres(x,p,q).items():
            w=m.W[key]
            ref=gp.output(z,gp.colour(p-x,q-p,key.split('/')[0]),np.array(w))
            np.testing.assert_allclose(out,ref,atol=2.e-15,rtol=0.)

    def test_limits(self):
        x,p,q,t=self.x,self.p,self.q,self.past
        for slot in (0,1):
            for dtype in (np.float32,np.float64):
                a,b,c,d=[v.astype(dtype)for v in (x,p,q,t)]
                gap=np.tile(np.array([0.,.125,.5,1.],dtype=dtype),448)[:,None]
                age=np.tile(np.array([1.,.5,0.,1.],dtype=dtype),448)[:,None]
                y=m.pic(a,b,c,slot=slot,past=d,gap=gap,age=age)
                lo,hi=m.ops['bounds'](c)
                for n,v in y.items():
                    self.assertEqual(v.dtype,dtype)
                    self.assertTrue(np.all((c+lo<=v)&(v<=c+hi)))
                    for j in range(4):
                        solo=m.pic(a[j::4],b[j::4],c[j::4],slot=slot,past=d[j::4],gap=gap[j,0],age=age[j,0])
                        np.testing.assert_array_equal(v[j::4],solo[n])

    def test_pairs(self):
        x,p,q,t=self.x,self.p,self.q,self.past
        for slot in (0,1):
            for g,n in [(0.,0.),(1.,1.),(1.,0.)]:
                y=m.pic(x,p,q,past=t,slot=slot,gap=g,age=n)
                for a,b in m.PAIRS:np.testing.assert_array_equal(y[a],y[b])
            active=m.pic(x,p,q,past=t,slot=slot,age=1.,usable=False)
            for a,b in m.PAIRS:self.assertGreater(np.max(abs(active[a]-active[b])),1.e-4)
            y=m.pic(x,p,q,gap=1.,slot=slot,past=t)
            f=q-p if slot else p-x
            v=np.clip(.4*f,np.maximum(-p,-q)if slot else -q,np.minimum(1.-p,1.-q)if slot else 1.-q)
            for key,d in m.centres(x,p+v if slot else p,q+v).items():
                ref=q+np.clip((q+v-q)+d,*m.ops['bounds'](q))
                for name in m.PLAN:
                    if key==m.SELECT[name]:np.testing.assert_allclose(y[name],ref,atol=1.e-14,rtol=0.)

    def test_history(self):
        x,p,q,t=self.x,self.p,self.q,self.past
        for slot in (0,1):
            for gap in (0.,.3,1.):
                kw=dict(slot=slot,gap=gap,age=.625)
                y=m.pic(x,p,q,past=t,usable=False,**kw)
                z=m.pic(x,p,q,past=np.full_like(t,np.nan),usable=False,**kw)
                w=m.pic(x,p,q,past=q-p if slot else p-x,usable=True,**kw)
                for k in y:
                    np.testing.assert_array_equal(y[k],z[k])
                    if gap==1. or not m.PLAN[k][1]:np.testing.assert_array_equal(w[k],z[k])
                a=(x,p,q,t,slot,q,t,q[:,0],t[:,0],t[:,:2])
                b=(*a[:3],np.nan,slot,np.nan,*a[6:])
                for k,j in zip(m.batch(a).values(),m.batch(b).values(),strict=True):np.testing.assert_array_equal(k,j)

    def test_evidence(self):
        x,p,q,t=self.x,self.p,self.q,self.past
        for slot in (0,1):
            F=(p*p).sum(-1,keepdims=True)
            R=(q*q).sum(-1,keepdims=True)
            c,d=m.old['VAR'][slot]['identity']
            v=3.*(c+.25)/255.**2
            for b in (0.,.25,1.):
                expected=.75*(1.-b)*np.maximum(0.,F-2.*R-v)/(F+R+v+d*F)
                np.testing.assert_allclose(m.innovation(p,q,b,.75,slot,False),expected,atol=1.e-15,rtol=0.)
                for f,r,valid in ((p,p,False),(p,q,True),(p*1.e-5,q*0.,False)):
                    np.testing.assert_array_equal(m.innovation(f,r,b,.75,slot,valid),np.zeros_like(F))
                res=m.pic(x,p,q,age=.75,gap=b,slot=slot,past=t,usable=True)
                for a,k in m.PAIRS:np.testing.assert_array_equal(res[a],res[k])

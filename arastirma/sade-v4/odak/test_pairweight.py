import unittest
import numpy as np
import pairweight as p


class TestReliability(unittest.TestCase):
    def setUp(self):
        self.z=np.random.default_rng(630712).uniform(-1.,1.,(4,16384,3))
        a,b,u,v=self.z
        a[:500]=b[:500]=0.
        b[500:1000]=-a[500:1000]
        a[1000:1500]=b[1000:1500]
        u[1500:2000]=v[1500:2000]=0.
        u[2000:2500]=-v[2000:2500]
        a[2500:3000]*=1.e-11
        v[3000:3500]*=1.e-12

    def test_direct(self):
        a,b,u,v=self.z
        for slot in (0,1):
            x,y=(v,u)if slot else (u,v)
            for name,(da,db,w,r,det)in p.solve(a,b,u,v,slot).items():
                self.assertTrue((w>=0.).all()and(w<=1.).all()and(det>=1.).all())
                # Independently construct the five least-squares residual rows.
                q=np.sqrt(w)
                z=np.sqrt(1.-w)
                t=np.zeros_like(r)
                B=np.stack([1.+t,t,t,q,t,z,-r*z,z,-r*q,r*q],-1).reshape(-1,5,2)
                d=np.stack([x,q*y,t*x,t*x,t*x],1)
                Bt=B.transpose(0,2,1)
                ans=np.linalg.solve(Bt@B,Bt@d)
                np.testing.assert_allclose(ans,np.stack([da,db]if not slot else [db,da],1),atol=1.e-13,rtol=0.)

    def test_endpoints(self):
        old=p.c.solve(*self.z,1)
        for w,key in ((0.,'coupled'),(1.,'balance')):
            out=p.solve(*self.z,1,force=w)['constant'][:2]
            np.testing.assert_allclose(out,old[key],atol=1.e-13,rtol=0.)

    def test_symmetry(self):
        a,b,u,v=self.z
        direct=p.solve(a,b,u,v,0)
        reverse=p.solve(b,a,v,u,1)
        perm=p.solve(*(z[:,::-1]for z in self.z),0)
        for k in direct:
            np.testing.assert_allclose(direct[k][:2],reverse[k][:2][::-1],atol=1.e-13,rtol=0.)
            np.testing.assert_allclose(direct[k][:2],np.asarray(perm[k][:2])[:,:,::-1],atol=1.e-13,rtol=0.)

    def test_kernel(self):
        src='head'+p.c.CONTROL+'tail'
        result=p.laws(src)
        self.assertEqual(result['plum'],src)
        self.assertEqual(tuple(result),p.NAMES)
        self.assertEqual(len(set(result.values())),4)
        for text in list(result.values())[1:]:
            self.assertIn(p.c.GATE,text)
            self.assertNotIn('imageLoad',text)
            self.assertIn('detR=',text)


if __name__=='__main__':
    unittest.main()

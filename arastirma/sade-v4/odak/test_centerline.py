import unittest
import numpy as np
import centerline as c


class TwoIncrements(unittest.TestCase):
    def setUp(self):
        self.z=np.random.default_rng(321716).uniform(-1.,1.,(4,2048,3))
        a,b=self.z[:2]
        a[:10]=b[:10]=0.
        b[10:31]=-a[10:31]
        a[31:60]=b[31:60]
        a[60:87]*=1.e-10
        b[87:152]*=1.e-9

    def test_stationary(self):
        a,b,u,v=self.z
        rho=2.*(a*b).sum(1)/((a*a+b*b).sum(1)+3./255.**2)
        self.assertTrue((abs(rho)<1.).all())
        for slot in (0,1):
            for law,(p,q) in c.solve(a,b,u,v,slot).items():
                if law=='sum':
                    np.testing.assert_allclose(p,q)
                    np.testing.assert_allclose(p+q,u+v)
                    continue
                if law=='balance':
                    t=rho*rho
                    H=np.stack([1.+t,-t,-t,1.+t],axis=-1).reshape(-1,2,2)
                    rhs=np.stack((u,v),axis=1)
                else:
                    self.assertEqual(law,'coupled')
                    H=np.stack([1.+rho*rho,-rho,-rho,np.full_like(rho,2.)],axis=-1).reshape(-1,2,2)
                    rhs=np.stack((v if slot else u,np.zeros_like(v)),axis=1)
                    if slot:p,q=q,p
                np.testing.assert_allclose(np.stack((p,q),axis=1),np.linalg.solve(H,rhs),atol=1.e-13,rtol=0.)

    def test_symmetry(self):
        a,b,u,v=self.z
        actual=c.solve(a,b,u,v,0)
        reverse=c.solve(b,a,v,u,1)
        order=[2,0,1]
        perm=c.solve(*(x[:,order]for x in self.z),0)
        for name in c.NAMES[1:]:
            for i in range(2):
                np.testing.assert_allclose(actual[name][i],reverse[name][1-i],atol=1.e-14,rtol=0.)
                np.testing.assert_allclose(actual[name][i][:,order],perm[name][i],atol=1.e-14,rtol=0.)

    def test_bind(self):
        self.assertEqual(tuple(c.NAMES),('plum','sum','balance','coupled'))
        self.assertIs(c.record.__globals__['prepare'].__globals__['laws'],c.laws)
        source='A'+c.CONTROL+'B'
        out=c.laws(source)
        self.assertEqual(source,out['plum'])
        for name in c.NAMES[1:]:
            self.assertIn(c.GATE,out[name])
            self.assertNotIn('pairW',out[name])
            self.assertNotIn('imageLoad',out[name])
        with self.assertRaises(AssertionError):c.laws(source+source)


if __name__=='__main__':
    unittest.main()

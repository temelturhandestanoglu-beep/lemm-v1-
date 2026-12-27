import unittest
import numpy as np
import orbitband as b


class TestReflection(unittest.TestCase):
    def test_jacobian(self):
        rng=np.random.default_rng(8762149)
        u,v,h=rng.normal(size=(3,8192,3))
        scale=10.**rng.uniform(-5.,0.,(len(u),1))
        u*=scale
        v*=scale
        u[:128]=0.
        v[64:192]=0.
        h/=np.linalg.norm(h,axis=-1,keepdims=True)
        for i,j,k in ((1,0,1.),(0,1,1.),(1,-1,b.L1),(1,-2,b.L2)):
            dy=b.tangent(u,v,h*i,h*j)
            eps=2.e-7
            fd=(b.mirror(u+eps*h*i,v+eps*h*j)-b.mirror(u-eps*h*i,v-eps*h*j))/(2.*eps)
            np.testing.assert_allclose(dy,fd,rtol=0.,atol=4.e-8)
            self.assertLess(np.linalg.norm(dy,axis=-1).max(),k)

    def test_constraints(self):
        w=np.r_[np.zeros(17),np.full(6,.35),np.full(6,.12),.05]
        self.assertTrue(b.valid(w))
        for j,value in ((23,.01),(17,.01),(29,-.01),(18,1.1),(20,np.nan)):
            bad=w.copy()
            bad[j]=value
            self.assertFalse(b.valid(bad))
        w[17]=1.
        w[23]=.10
        self.assertFalse(b.valid(w))
        self.assertTrue(b.valid(np.zeros(30)))

    def test_knots(self):
        a=np.array([-25.,-24.5,-24.,-6.5,-6.,-.5,0.,.5,5.5,6.,23.5,24.,25.])
        p=np.array(np.meshgrid(a,a,a)).reshape(3,-1).T/255.+.5
        x=np.full_like(p,.5)
        q=p[::-1].copy()
        w=np.r_[np.linspace(-.5,.1,17),np.linspace(.31,.74,6),np.linspace(.18,.78,6),.08]
        self.assertTrue(b.valid(w))
        def val(p,q):
            y=q+b.output(*b.design(x,p,q),w)
            return (y[:,[0,2]]-y[:,1:2])*255.
        init=val(p,q)
        for d in np.r_[np.eye(3),-np.eye(3)]/255.:
            for i,j in ((1,0),(0,1),(1,-1)):
                delta=val(p+i*d,q+j*d)-init
                self.assertLessEqual(abs(delta).max(),1.+1.e-10)

    def test_selection(self):
        case=lambda passed,g,v:[dict(passed=passed,w=[0.]*29+[g],results={'stored':{'rms':v}})]
        data=dict(zero=case(True,0.,1.),free=case(False,.01,2.),low=case(True,.03,3.))
        self.assertEqual(b.select(data),'low')
        data.pop('low')
        self.assertIsNone(b.select(data))


if __name__=='__main__':
    unittest.main()

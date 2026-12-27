import unittest,numpy as np
import crossleaf as c

class Basis(unittest.TestCase):
    def test_derivative(self):
        rng=np.random.default_rng(823126)
        x,p,q=rng.uniform(.01,.99,(3,1024,3))
        m=c.brightness(x,p)
        for key in c.TRIALS:
            g=c.channels(x,p,q,key)
            n=g.shape[-1]
            w=rng.normal(size=40+n)
            w[40:46]=rng.uniform(0,1,6)
            groups,width=c.size(key)
            w[46:]=rng.dirichlet([1.]*width,size=groups).ravel()
            a=c.raw(m,g,w)
            for k in range(3):
                b=c.raw(m,c.channels(x,p,q+np.eye(3)[k]/255.,key),w)
                z=(b-a)*255.+np.eye(3)[k]
                self.assertGreaterEqual(z.min(),-1.e-10)
                self.assertLessEqual(z.max(),1.+1.e-10)
                np.testing.assert_allclose(z[:,k],1.,atol=1.e-10,rtol=0.)
                self.assertLessEqual(abs(z[:,[0,2]]-z[:,1:2]).max(),1.+1.e-10)

    def test_neutral(self):
        x=np.random.default_rng(102).uniform(0,1,(110,3))
        for key in c.TRIALS:
            self.assertTrue(np.all(c.channels(x,x,x,key)==0.))
            self.assertTrue(np.all(c.brightness(x,x)==0.))

    def test_screen(self):
        rng=np.random.default_rng(117)
        r=tuple(rng.random((256,3))for _ in range(5))
        m=c.brightness(*r[:2])
        for key in c.TRIALS:
            z=c.channels(*r[:3],key)
            h=c.block(m,z,r)
            w=rng.random(len(h)-4)
            v=c.raw(m,z,w)+r[2]
            for j,index in enumerate((3,4,0,1)):
                u=np.r_[w,-np.eye(4)[j]]
                self.assertAlmostEqual(u@h@u,np.mean(((v-r[index])*255.)**2),places=7)

if __name__=='__main__':unittest.main()

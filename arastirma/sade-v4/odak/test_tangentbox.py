"""Kutu-teğet kesişimini bağımsız küçük problemlerle sınar."""
import unittest
import numpy as np
import tangentbox as t


class Polygon(unittest.TestCase):
    def setUp(self):
        self.rng=np.random.default_rng(35254)
        q=self.rng.integers(0,256,(100,3))
        self.q=np.vstack((q,[[0,0,0],[0,0,255],[255,0,0],[55,55,55],[25,50,75],[70,70,30]]))
        self.c=t.axis(self.q)
        self.lo,self.hi=(255.*v.T for v in t.rgb.bounds(self.q/255.))
        self.edges=list(t.edges(self.c,self.lo,self.hi))

    def test_axis(self):
        c=self.c
        np.testing.assert_allclose(c.mean(0),0.,rtol=0.,atol=1.e-14)
        diff=self.q[:,[0,2]]-self.q[:,1:2]
        np.testing.assert_allclose((diff*(c[[0,2]]-c[1]).T).sum(1),0.,rtol=0.,atol=1.e-12)
        np.testing.assert_allclose((c*c).mean(0),np.any(diff!=0,axis=1),rtol=0.,atol=1.e-14)

    def test_nearest(self):
        u,v=self.rng.uniform(-35.,35.,(2,len(self.q)))
        g,h=t.project(u,v,self.c,self.lo,self.hi,self.edges)
        d=g+self.c*h
        self.assertTrue((d>=self.lo-1.e-10).all()and(d<=self.hi+1.e-10).all())
        loss=t.support_gap(g,h,u,v,self.c,self.edges)
        self.assertLess(loss.max(),1.e-9)
        # Başka bir çözüm yolu. Her h'de g için kapalı aralık hesapla.
        for i in range(len(self.q)):
            low,high,c=self.lo[:,i],self.hi[:,i],self.c[:,i]
            if not c.any():
                self.assertEqual(h[i],0.)
                self.assertAlmostEqual(g[i],np.clip(u[i],max(low),min(high)))
                continue
            maxh=min((high[j]-low[k])/(c[j]-c[k])for j in range(3)for k in range(3)if c[j]>c[k])
            minh=max((high[j]-low[k])/(c[j]-c[k])for j in range(3)for k in range(3)if c[j]<c[k])
            def cost(y):
                x=np.clip(u[i],max(low-c*y),min(high-c*y))
                return (x-u[i])**2+(y-v[i])**2
            val=t.optimize.minimize_scalar(cost,bounds=(minh,maxh),method="bounded",
                                           options={"xatol":1.e-12})
            best=min(val.fun,cost(minh),cost(maxh))
            self.assertAlmostEqual((g[i]-u[i])**2+(h[i]-v[i])**2,best,places=5)

    def test_nonoptimal(self):
        z=np.zeros(len(self.q))
        u,v=z+5.,z+7.
        loss=t.support_gap(z,z,u,v,self.c,self.edges)
        self.assertGreater(loss.max(),1.)
        g,h=t.project(u,v,self.c,self.lo,self.hi,self.edges)
        self.assertTrue(((g-u)**2+(h-v)**2>=u**2+v**2-loss-1.e-10).all())

    def test_curvature(self):
        with self.assertRaises(AssertionError):t.check(7.46,[1.,2.],{})
        with self.assertRaises(AssertionError):t.check(7.46,[-.1,0.],{})


if __name__=="__main__":
    unittest.main()

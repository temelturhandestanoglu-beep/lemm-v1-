"""Renk normu, elips izdüşümü ve tam sayı alt sınırını sentetik örneklerde doğrula."""
from fractions import Fraction as F
import unittest
import numpy as np

import rotbound as r


class Rotation(unittest.TestCase):
    def test_metric(self):
        z=np.random.default_rng(641).integers(-255,256,(1000,3))
        u=r.coords(z)
        np.testing.assert_array_equal(r.dot(u,u),6*(z*z).sum(1))
        np.testing.assert_array_equal(u[1]**2+u[2]**2,2*((z[:,[0,2]]-z[:,1:2])**2).sum(1))

    def test_hard(self):
        z=np.array([[2.,1.,2.,0.],[0.,1.,3.75,4.5],[0.,0.,0.,0.]])
        q=np.zeros_like(z)
        q[2]=-4.
        y,mu=r.project(z,q)
        np.testing.assert_allclose(y[0],z[0],rtol=0.,atol=0.)
        np.testing.assert_allclose(y[1],[0.,1.5,4.,4.5],rtol=0.,atol=1.e-12)
        np.testing.assert_allclose(y[2],[-4.,-np.sqrt(13.75),0.,0.],rtol=0.,atol=1.e-12)
        np.testing.assert_allclose(mu,[1.,1.,.1875,0.],rtol=0.,atol=1.e-12)

    def test_continuous_directions(self):
        rng=np.random.default_rng(321)
        z=rng.normal(size=(3,64))
        q=rng.normal(size=(3,64))*2.
        radii=np.hypot(q[1],q[2])
        u,m=r.project(z,q)
        np.testing.assert_allclose(np.hypot(u[1],u[2]),np.maximum(radii,np.hypot(z[1],z[2])),
                                   rtol=0.,atol=1.e-11)
        angle=np.arange(20000)*(2.*np.pi/20000)
        for i in range(64):
            all_costs=3.*(radii[i]*np.cos(angle)-z[1,i])**2+(radii[i]*np.sin(angle)-z[2,i])**2
            self.assertLessEqual(3.*(u[1,i]-z[1,i])**2+(u[2,i]-z[2,i])**2,all_costs.min()+1.e-10)

    def test_floor(self):
        p=np.array([[1,12,51],[55,52,177],[2,71,0]],dtype=np.int64)
        nums=np.array([0,r.M//3,r.M],dtype=np.int64)
        r2=np.array([0,23,213],dtype=np.int64)
        k=57
        out=r.dual_floor(p,k,nums,r2)
        for (a,b,h),n,s,lower in zip(p.T.tolist(),nums.tolist(),r2.tolist(),out,strict=True):
            m=F(n,r.M)
            exact=k*m*s-F(2*a*a,k)-F(9*b*b,k)/(3-m)
            if m!=1:exact-=F(h*h,k)/(1-m)
            self.assertGreaterEqual(exact,lower)
            self.assertLess(exact-lower,4)
        p[2,-1]=1
        with self.assertRaises(AssertionError):
            r.dual_floor(p,k,nums,r2)

    def test_integer_witness(self):
        raw=np.random.default_rng(18).integers(0,256,(4,100,3))
        data=np.stack([r.coords(t)for t in raw])
        p,k=r.centres(data,[r.B//2,r.B//4,0])
        w,m=r.witness(p,k,data[-1])
        result=r.moments(data,p,k,w,m)
        self.assertIs(type(result["minimum"]),int)
        self.assertIs(type(result["norm"]),int)
        self.assertTrue(all(type(c)is int for c in result["cross"]))
        w[1:,0]=0
        with self.assertRaises(AssertionError):r.moments(data,p,k,w,m)
        with self.assertRaises(ValueError):r.centres(data,[0,r.B,0])


if __name__=="__main__":
    unittest.main()

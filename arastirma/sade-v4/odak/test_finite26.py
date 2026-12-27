import unittest
import numpy as np
import finite26 as f
import local26 as l


class FiniteTest(unittest.TestCase):
    def test_lipschitz(self):
        rng=np.random.default_rng(511)
        u=np.array([0.,1.,.01,.05,.25,.5,.75,.95,.999])
        a,z,d=np.meshgrid(u,u,2*u-1)
        a,z,d=map(lambda x:x.reshape(-1,3),(a,z,d))
        for k in f.NAMES[1:]:
            for i,t,r in [(a,z,d),(rng.random((2048,3)),rng.random((2048,3)),rng.uniform(-1,1,(2048,3)))]:
                value=f.estimate(k,i,t,r)
                self.assertTrue(np.isfinite(value).all())
                np.testing.assert_allclose(f.estimate(k,i,i,r),r,rtol=1e-13)
                self.assertTrue((np.abs(value-r)<=np.abs(t-i)+1.e-14).all())

    def test_monotone(self):
        for k in ('slope','tangent'):
            z=np.linspace(0.,1.,257)[:,None]
            d=np.array([-.5,.03,.18])
            for i in (0.,.17,.4,.78,1.):
                self.assertTrue((np.diff(z+f.estimate(k,i,z,d),axis=0)>=0).all())

    def test_low_risk(self):
        x=np.array([.6,.8,.7])
        z=np.array([.7,.8,.8])
        d=np.array([.06,.01,-.1])
        for k in f.NAMES[1:]:
            np.testing.assert_allclose(f.estimate(k,x,z,d),d*l.scale(z)/l.scale(x))

    def test_shader(self):
        src=l.model(l.template(),'echo').replace('vec3 gainL=obsT','vec3 gainL=vec3(0.); gainL=obsT')
        for k in f.NAMES[1:]:
            out=f.change(src,k)
            self.assertEqual(out.count('carry26('),5)
            self.assertNotIn('nextT=gainL',out)
            self.assertIn('if(trustT)nextT=obsT;',out)
            self.assertIn('v4_abs(predicted26-obsT)<=.5/255.',out)
            for item in ('barrier(', 'imageStore(', 'imageLoad(', 'texelFetch(', 'texture(', 'post('):
                self.assertEqual(src.count(item),out.count(item))


if __name__=='__main__':unittest.main()

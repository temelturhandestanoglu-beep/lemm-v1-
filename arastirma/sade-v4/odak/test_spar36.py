import unittest
import numpy as np
import spar36 as s

class Direction(unittest.TestCase):
    def setUp(self):
        self.x=np.array([.99,.01,.7])
        self.i=np.array([.91,.09,.69])
        self.f=np.array([-.056,.056,-.007])
    def test_inward(self):
        for k in s.NAMES[1:]:
            a,b,mask=s.estimate(k,self.x,self.i,self.f)
            np.testing.assert_array_equal(mask,[True,True,False])
            np.testing.assert_allclose(a[:2],self.f[:2]*(1 if k=='spar' else 99/91))
            self.assertAlmostEqual(a[0],-a[1])
            self.assertAlmostEqual(b[0],-b[1])
            self.assertAlmostEqual(a[2],s.project('pinion',self.i,self.x,self.f)[2])
            if k=='jib':self.assertAlmostEqual(b[0]/a[0],1-abs(self.f[0])/self.i[0])
    def test_consistent_direction(self):
        for f in (self.f*0,-self.f,self.f*3):
            for k in s.NAMES[1:]:
                a,b,mask=s.estimate(k,self.x,self.i,f)
                self.assertFalse(mask.any())
                np.testing.assert_array_equal(a,s.project('pinion',self.i,self.x,f))
        with np.errstate(all='raise'):
            self.assertFalse(s.estimate('jib',self.x,np.array([0.,1.,.5]),self.f*0)[2].any())
    def test_bound(self):
        rng=np.random.default_rng(36001)
        x=rng.uniform(.96,1.,3)
        for _ in range(200):
            i=rng.uniform(.5,.86,3)
            f=-rng.uniform(.01,1.,3)*s.scale(i)
            a,b,mask=s.estimate('jib',x,i,f)
            self.assertTrue(mask.all())
            np.testing.assert_allclose(x+a+b,x*(1+f/i)**2)
            self.assertTrue(np.all((x+a+b>=0)&(a<0)&(b<0)))
            z,y,_=s.estimate('jib',1-x,1-i,-f)
            np.testing.assert_allclose(a,-z)
            np.testing.assert_allclose(b,-y)
    def test_shader(self):
        src='\n'.join((s.FLAG,s.CREST,s.DECL,s.FIRST,s.SECOND))
        for k in s.NAMES[1:]:
            out=s.change(src,k)
            self.assertEqual(out.count(s.GUARD),1)
            self.assertEqual(s.DIRECTION in out,k!='spar')
            self.assertEqual(s.BOTH in out,k=='jib')
            for op in ('V3','imageLoad(','imageStore(','texture(','texelFetch(','barrier('):
                self.assertNotIn(op,out)
        with self.assertRaises(ValueError):s.change(src,'x')
if __name__=='__main__':unittest.main()

import unittest
import numpy as np
import pawl33 as p

class Crossing(unittest.TestCase):
    def setUp(self):
        self.x=np.array([.08,.92,.5])
        self.i=np.array([.007,.993,.45])
        self.f=np.array([.003,-.003,.02])
    def test_two_extremes(self):
        for k in p.NAMES[1:]:
            a,b,m=p.solve(k,self.x,self.i,self.f)
            self.assertEqual(m.tolist(),[True,True,False])
            self.assertAlmostEqual(a[0],-a[1])
            self.assertAlmostEqual(a[0],b[0])
            self.assertAlmostEqual(a[0],-.035 if k=='axle'else .003)
            if k=='axle':
                np.testing.assert_allclose((a+b)[:2],(self.i-self.x+self.f)[:2])
            self.assertAlmostEqual(a[2],.02*p.scale(.5)/p.scale(.45))
    def test_weak_uncertainty(self):
        for k in p.NAMES[1:]:
            a,b,m=p.solve(k,self.x,self.i,self.f/100)
            self.assertEqual(m.tolist(),[k=='pawl']*2+[False])
    def test_inactive(self):
        for k in p.NAMES[1:]:
            for x,i,f in [(self.x,self.i,-self.f),(self.x,self.i,self.f*4),
                         (self.x,self.x,self.f),(self.x,np.array([0.,1.,.45]),self.f*.001)]:
                a,b,m=p.solve(k,x,i,f)
                self.assertFalse(m.any())
                np.testing.assert_array_equal(a,p.p.project('pinion',i,x,f))
                np.testing.assert_array_equal(b,p.p.project('pinion',i,np.clip(x+a,0.,1.),f))
    def test_shader(self):
        for k in p.NAMES[1:]:
            src='\n'.join(('bool trustT=false;',p.GATE,p.ACCEPT,p.FIRST,p.SECOND))
            s=p.change(src,k)
            for term in ('!has33','!trustT','pc.slot==1u','has33=true','flag33','share33'):self.assertIn(term,s)
            for op in ('V3','imageLoad(','imageStore(','texture(','texelFetch(','barrier('):self.assertNotIn(op,s)
        with self.assertRaises(ValueError):p.change('','none')
if __name__=='__main__':unittest.main()

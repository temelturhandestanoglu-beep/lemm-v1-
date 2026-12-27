import unittest
import numpy as np
import heddle32 as h

class Heddle(unittest.TestCase):
    def test_quiet(self):
        x=np.array([.2,.1,.08])
        self.assertIsNone(h.gain(np.array([0.,.8,.7]),x*.1))
        self.assertIsNone(h.gain(np.array([1.,.6,.4]),x*.1))
        self.assertIsNone(h.gain(x,2*h.p.scale(x)))
        np.testing.assert_allclose(h.gain(x,h.p.scale(x)),np.ones(3))
    def test_branches(self):
        x=np.array([.18,.29,.3])
        a=np.array([.9,.29,.25])
        y=np.array([.42,.15,.12])
        g=np.array([.22,.21,.6])
        edge=np.array([x,a,a,x])
        many=np.array([x,a,y,x])
        for k in h.NAMES[1:]:
            self.assertIsNone(h.select(k,x,edge,[]))
        self.assertIsNone(h.select('flax',x,many,[g]))
        np.testing.assert_array_equal(h.select('flax',x,edge,[g]),g)
        np.testing.assert_array_equal(h.select('heddle',x,many,[g]),g)
        self.assertIsNone(h.select('satin',x,edge,[g]))
        self.assertIsNone(h.select('satin',x,edge,[g,g+.01]))
        np.testing.assert_array_equal(h.select('satin',x,many,[g,g+.007]),g)
    def test_response(self):
        g=np.random.default_rng(3112)
        for _ in range(300):
            i,z,a=g.random((3,3))
            b=a+g.uniform(-2./255,2./255,3)
            self.assertLessEqual(np.max(abs((h.p.scale(z)-h.p.scale(i))*(b-a))),.5/255.)
    def test_guards(self):
        p=h.p
        src='\n'.join([p.FLAG,p.START,p.CREST,p.THOLE,p.FIRST,p.NEXT,p.END,h.c.OLD])
        for k in h.NAMES[1:]:
            q=h.change(src,k)
            self.assertIn('const float h31=0.;',q)
            self.assertIn(p.START,q)
            self.assertIn('if(edge29){goT=true;}',q)
            self.assertIn('edge29=false;',q)
            self.assertNotIn('V3',q)
            for op in ('imageLoad(','imageStore(','texelFetch(','texture(','barrier('):
                self.assertEqual(src.count(op),q.count(op))
            self.assertEqual('count32>=2' in q,k=='satin')
            self.assertEqual('binary32' in q,k=='flax')
        with self.assertRaises(ValueError):h.change(src,'unknown')
if __name__=='__main__':unittest.main()

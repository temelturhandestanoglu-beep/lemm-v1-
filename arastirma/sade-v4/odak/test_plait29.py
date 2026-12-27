import unittest
import numpy as np
import plait29 as m
import local26 as l

class Plait(unittest.TestCase):
    def test_two_directions(self):
        x=np.array([.23,.04,.12])
        a=np.tile(x,(4,1))
        self.assertFalse(m.edge(x,a))
        a[0]=2*x
        self.assertFalse(m.edge(x,a))
        a[1,2]=.01
        self.assertFalse(m.edge(x,a))
        a[0,1]+=.001
        self.assertTrue(m.edge(x,a))
        self.assertTrue(m.edge(x[::-1],a[[2,1,3,0],::-1]))
    def test_scale(self):
        g=np.random.default_rng(733)
        for _ in range(100):
            i,j,z=g.random((3,3))
            f=g.uniform(-.35,.35,3)
            d=g.uniform(-1.,1.,3)*l.scale(j)
            np.testing.assert_array_equal(m.estimate(i,i,f,j,d),f)
            np.testing.assert_allclose(m.estimate(i,z,f,j,d),f+(l.scale(z)-l.scale(i))*d/l.scale(j),atol=1.e-14)
            self.assertTrue(np.all(np.abs(m.estimate(i,z,f,j,d)-f)<=np.abs(i-z)+1e-14))
            np.testing.assert_array_equal(m.estimate(i,z,f,j,2*l.scale(j)),f)
    def test_old_ages(self):
        self.assertFalse(m.reuse(0,1.,5/6))
        self.assertFalse(m.reuse(1,1.,1.))
        self.assertFalse(m.reuse(0,.998,2/3))
        self.assertTrue(m.reuse(1,1.,5/6))
        self.assertTrue(m.reuse(0,1.,2/3))
    def test_memory(self):
        for x in range(16):
            for y in range(16):
                for p,q in m.SHIFT:
                    for a,b in [(0,0),*m.SHIFT]:
                        i,j=x+p+a,y+q+b
                        self.assertTrue(-2<=i<=17 and -2<=j<=17)
                        self.assertTrue(7*l.r.position(i,j)+6<6832)
    def test_laws(self):
        src='\n'.join([m.FLAG,m.START,m.CREST,m.THOLE,m.FIRST,m.NEXT,m.END])
        for name in m.NAMES[1:]:
            q=m.change(src,name)
            self.assertEqual('v4_gap<1.'in q,name=='twill')
            self.assertEqual('gain29='in q,name!='tuck')
            for op in ('imageStore(','imageLoad(','texture(','barrier(','texelFetch('):
                self.assertEqual(src.count(op),q.count(op))
            self.assertNotIn('V3',q)

if __name__=='__main__':unittest.main()

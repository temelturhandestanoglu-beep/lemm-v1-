import unittest
import numpy as np
import shuttle28 as s
import local26 as l


class Decision(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(len(set(s.RING)),16)
        self.assertNotIn((0,0),s.RING)
        staged={(x,y) for lo,hi,left,right in ((-9,-5,0,15),(-4,-1,-4,19),
            (0,15,-9,24),(16,19,-4,19),(20,24,0,15))
            for x in range(left,right+1) for y in range(lo,hi+1)}
        ids={l.r.position(*p) for p in staged}
        self.assertEqual(len(ids),len(staged))
        for i,j in s.RING:
            for y in range(16):
                for x in range(16):
                    self.assertIn((x+i,y+j),staged)
                    self.assertTrue(0<=l.r.position(x+i,y+j)<1024)
    def test_observed(self):
        a=np.array([.1,.03,.08])
        b=np.array([.02,.04,.07])
        x=np.array([.2,.3,.4])
        i=x-.1
        d=s.project(x+a,i,b)
        np.testing.assert_allclose(s.infer(1,x,i,d,a,b),[a,b])
        np.testing.assert_allclose(s.infer(1,x,i,d+.1/255.,a,b),[a,b+.1/255.])
        self.assertIsNone(s.infer(1,x,i,d+.51/255.,a,b))
        self.assertIsNone(s.infer(0,x,x,a+.51/255.,a,b))
        np.testing.assert_allclose(s.infer(0,x,x,a+.1/255.,a,b),[a+.1/255.,b])
        np.testing.assert_allclose(s.project(np.zeros(3),x,b),b)
    def test_consensus(self):
        a=np.array([0.,.1,.2])
        self.assertFalse(s.consensus([a]))
        self.assertTrue(s.consensus([a,a]))
        self.assertTrue(s.consensus([a,a+.9/255.]))
        self.assertFalse(s.consensus([a,a+.8/255.,a-.8/255.]))
    def test_codegen(self):
        src='\n'.join(('bool goT=false,flatR26=false,reuse27=false;',s.GATE,
                        'shown[0]=dT;','shown[1]=nextT;'))
        for k in s.NAMES[1:]:
            text=s.change(src,k)
            self.assertEqual('count28>=2'in text,k=='spool')
            self.assertEqual('if(crest26 && !flatR26'in text,k!='loom')
            for op in ('imageLoad(','imageStore(','barrier(','texelFetch(','texture('):
                self.assertEqual(text.count(op),src.count(op))
            self.assertIn('if(paired28)nextT=',text)
            self.assertIn('any(greaterThanEqual(ip+offset28',text)
            self.assertNotIn('V3',text)
        with self.assertRaises(ValueError):s.change(src,'unknown')


if __name__=='__main__':unittest.main()

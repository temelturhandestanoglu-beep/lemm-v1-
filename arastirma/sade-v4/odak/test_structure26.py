import unittest
import numpy as np
import structure26 as m

class Test(unittest.TestCase):
    def test_covered(self):
        staged={(x,y)for lo,hi,left,right in ((-9,-5,0,15),(-4,-1,-4,19),(0,15,-9,24),
                                               (16,19,-4,19),(20,24,0,15))
                for x in range(left,right+1)for y in range(lo,hi+1)}
        for k in ('contour','orbit'):
            dirs=m.offsets(k)
            self.assertEqual(len(set(dirs)),len(dirs))
            self.assertEqual(set(dirs),set((-x,-y)for x,y in dirs))
            for x,y in staged:
                if not (0<=x<16 and 0<=y<16):continue
                for a,b in dirs:
                    for i,j in m.l.diamond(2 if k=='orbit'else 1):
                        self.assertIn((x+a+i,y+b+j),staged)
    def test_origin(self):
        self.assertNotIn('same26',m.subroute('origin'))
        for k in m.NAMES[1:]:
            text=m.subroute(k)
            self.assertIn('pc.slot==1u && now_at(g_place[0]).a>=.999',text)
            for op in ('imageLoad','imageStore','texelFetch','mix(','texture('):
                self.assertNotIn(op,text)
    def test_orientation(self):
        a=np.arange(75).reshape(5,5,3)
        b=np.rot90(a).copy()
        self.assertTrue(m.same(a,b,'orbit'))
        self.assertFalse(m.same(a,b,'contour'))
        b[0,2,0]+=1
        self.assertFalse(m.same(a,b,'orbit'))
        self.assertTrue(m.same(a,a,'contour'))
if __name__=='__main__':unittest.main()

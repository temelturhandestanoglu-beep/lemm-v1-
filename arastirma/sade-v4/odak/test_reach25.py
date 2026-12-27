import unittest
import reach25 as r

class Reach(unittest.TestCase):
    def test_slots(self):
        # Independent union of adjacent rows staged by read_group and outer_place.
        staged={(x,y) for lo,hi,left,right in ((-9,-5,0,15),(-4,-1,-4,19),
            (0,15,-9,24),(16,19,-4,19),(20,24,0,15))
            for x in range(left,right+1) for y in range(lo,hi+1)}
        self.assertEqual(len(staged),2*256+384)
        loc={r.position(x,y) for x,y in staged}
        self.assertEqual(len(loc),len(staged))
        self.assertGreaterEqual(min(loc),0)
        self.assertLess(max(loc),1024)
        for y in range(16):
            for x in range(16):
                cells=r.places(x,y)
                self.assertEqual(len(cells),12)
                self.assertTrue(set(cells)<=staged)
                self.assertEqual(cells[:4],[(-9,y),(24,y),(x,-9),(x,24)])
    def test_variants(self):
        src=r.c.CONTROL+r.t.MARK
        q=r.laws(src)
        self.assertEqual(tuple(q),r.NAMES)
        self.assertEqual(len(set(q.values())),4)
        for j,k in enumerate(r.NAMES[1:]):
            extra=q[k].split('/* transport */')[1]
            self.assertIn('aL<=.75',extra)
            self.assertEqual('predictL' in extra,j==2)
            self.assertEqual('line_at(yL)'in extra,j!=0)
            self.assertNotIn('imageLoad',extra)
            self.assertNotIn('imageStore',extra)
            self.assertNotIn('texture',extra)
            self.assertEqual(extra.count('colour_at('),4)
if __name__=='__main__':unittest.main()

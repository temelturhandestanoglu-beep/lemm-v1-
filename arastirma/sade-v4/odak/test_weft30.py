import unittest
import weft30 as w
from weft30 import p

class Weft(unittest.TestCase):
    def setUp(self):
        self.src='\n'.join([p.FLAG,p.START,p.CREST,p.THOLE,p.FIRST,p.NEXT,p.END])
    def test_mask(self):
        for n in w.SLOTS:
            q=w.change(self.src,n)
            self.assertIn(p.START,q)
            self.assertNotIn(w.BROAD,q)
            self.assertNotIn('v4_gap<1.',q)
            self.assertNotIn('V3',q)
            self.assertIn('gain29=',q)
            for op in ('imageStore(','imageLoad(','texture(','barrier(','texelFetch('):
                self.assertEqual(self.src.count(op),q.count(op))
    def test_slot_partition(self):
        q=w.change(self.src,'weft')
        self.assertIn('edge29=g_here>0.',q)
        for slot,n in enumerate(('warp','purl')):
            self.assertEqual(q.replace('edge29=g_here>0.',f'edge29=pc.slot=={slot}u && g_here>0.'),w.change(self.src,n))
    def test_fail_closed(self):
        with self.assertRaises(ValueError):w.change(self.src,'other')
        with self.assertRaises(Exception):w.change(self.src.replace(p.START,''),'weft')

if __name__=='__main__':unittest.main()

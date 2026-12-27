import unittest
import numpy as np
import mast35 as m

class Limits(unittest.TestCase):
    def test_common_light(self):
        for a,b in [(-.2,.1),(.6,.1),(.1,-.4)]:
            self.assertTrue(m.coherent(np.full(3,a),np.full(3,b)))
    def test_opposite(self):
        v=np.array([.48,0.,0.])/255
        self.assertTrue(m.coherent(v,v))
        self.assertFalse(m.coherent(v,-v))
        self.assertFalse(m.coherent(v,v*1.1))
        self.assertFalse(m.coherent(v*0,np.array([0,.42,-.09])/255))
    def test_source(self):
        f=np.arange(3.)/255
        e=-f*3
        for n in m.NAMES[1:]:
            np.testing.assert_array_equal(m.share(n,0.,e,f),f)
            np.testing.assert_allclose(m.share(n,.15,e,f),f if n=='mast'else -f)
        with self.assertRaises(ValueError):m.share('x',.5,e,f)
    def test_code(self):
        src='\n'.join(('bool trustT=false;',m.m.GATE,m.m.ACCEPT,m.m.FIRST,m.m.SECOND,m.r.WALL,m.r.LAST))
        for n in m.NAMES[1:]:
            s=m.apply(src,n)
            self.assertEqual(m.MATCH in s,n=='cleat')
            self.assertEqual(m.OBS in s,n!='mast')
            self.assertIn('!has33',s)
            self.assertIn('flatR26',s)
            for op in ('V3','imageLoad(','imageStore(','texture(','texelFetch(','barrier('):self.assertNotIn(op,s)
if __name__=='__main__':unittest.main()

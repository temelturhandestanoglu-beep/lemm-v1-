import unittest
import numpy as np
import rivet27 as s


class Decision(unittest.TestCase):
    def test_equality(self):
        for k in s.NAMES[1:]:
            self.assertTrue(s.use(k,0,.999,True,.5,.5/255.))
            self.assertFalse(s.use(k,1,1,True,0.,0.))
            self.assertFalse(s.use(k,0,.998,True,0.,0.))
            self.assertEqual(s.use(k,0,1,False,.5,0.),k!='rivet')
            self.assertEqual(s.use(k,0,1,True,.5,.5001/255.),k=='tenon')
            self.assertEqual(s.use(k,0,1,True,.8,0.),k!='tenon')
        self.assertFalse(s.use('tenon',0,1,True,float(np.float16(.667)),0.))

    def test_scopes(self):
        src='\n'.join((s.FLAG,s.GATE,s.LOOP))
        for k in s.NAMES[1:]:
            text=s.change(src,k)
            self.assertIn('pc.slot==0u && now_at(g_place[0]).a>=.999',text)
            self.assertIn('if(reuse27)',text)
            self.assertIn('nextT=other27;',text)
            self.assertEqual('&& crest26' in text,k=='rivet')
            self.assertEqual('g_here' in text,k=='tenon')
            for op in ('barrier(', 'imageLoad(', 'imageStore(', 'wall_here(', 'post('):
                self.assertEqual(text.count(op),src.count(op))


if __name__=='__main__':unittest.main()

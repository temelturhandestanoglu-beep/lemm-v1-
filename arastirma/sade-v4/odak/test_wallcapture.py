import unittest
import numpy as np
import wallcapture as w
from summary import read


class ContrastTest(unittest.TestCase):
    def test_slot(self):
        x,p,q,r,s=np.random.default_rng(99071).uniform(0.,1.,(5,4096,3))
        for slot in (0,1):
            P,Q=w.phase(p,q,r,s,slot)
            a,b=P-x,Q-P
            if not slot:
                self.assertTrue(np.array_equal(P,r))
                np.testing.assert_allclose(Q,np.clip(r+q-p,0.,1.),rtol=0.,atol=3.e-16)
            else:
                self.assertTrue(np.array_equal(P,p))
                np.testing.assert_allclose(Q,np.clip(p+s-r,0.,1.),rtol=0.,atol=3.e-16)
            valid=(Q>0.)&(Q<1.)
            np.testing.assert_allclose(a,r-x if slot==0 else p-x,rtol=0.,atol=1.e-15)
            np.testing.assert_allclose(b[valid],(q-p if slot==0 else s-r)[valid],rtol=0.,atol=1.e-15)

    def test_shader(self):
        with self.assertRaises(AssertionError):w.laws('unverified')
        programs=w.laws('begin'+w.END+'finish')
        self.assertEqual(tuple(programs),w.NAMES)
        self.assertEqual(programs['plum'],'begin'+w.END+'finish')
        for name,shader in programs.items():
            self.assertTrue(shader.startswith('begin') and shader.endswith('finish'))
            self.assertNotIn('imageLoad',shader)
            if name!='plum':self.assertNotIn('mix(',shader)
        self.assertEqual(len(set(programs.values())),4)

    def test_mutation(self):
        self.assertEqual(w.NAMES,('plum','plain','full','phase'))
        self.assertEqual(w.NETS,('base','alt'))
        self.assertEqual(read('parity_orchard')['results']['plum']['clean'],
                         read('surface_orchard')['capture']['generated']['plum/v.comp'])


if __name__=='__main__':
    unittest.main()

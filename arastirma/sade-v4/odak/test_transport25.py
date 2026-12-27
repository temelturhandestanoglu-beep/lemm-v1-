import unittest
from pathlib import Path
import numpy as np
import transport25 as a
class Transport(unittest.TestCase):
    def test_exact_and_endpoints(self):
        x=np.linspace(0.,1.,357)[:,None]
        y=x[::-1]
        for mode in ('odds','curve'):
            np.testing.assert_allclose(a.transfer(mode,x,y,x),y-x,atol=1e-14)
            for z in (0.,.5,1.):
                self.assertTrue(np.isfinite(a.transfer(mode,x,y,z)).all())
                np.testing.assert_array_equal(a.transfer(mode,x,x,z),0.)
    def test_mobius(self):
        x=np.linspace(.005,.995,417)
        for k in (.2,1.,4.):
            f=lambda z:k*z/(1.+(k-1.)*z)
            y=f(x)
            np.testing.assert_allclose(y+a.transfer('odds',x,y,y,0.),f(y),atol=1.e-14)
            np.testing.assert_allclose(a.transfer('curve',x,y,y,0.),(y-x)*y*(1.-y)/(x*(1.-x)),atol=1.e-14)
    def test_family(self):
        src='stub'+a.c.CONTROL+a.MARK
        names=a.laws(src)
        self.assertEqual(tuple(names),a.NAMES)
        self.assertEqual(len(set(names.values())),4)
        for k in a.NAMES[1:]:
            s=names[k].split('/* transport */')[1].split(a.MARK)[0]
            self.assertNotIn('imageLoad',s)
            self.assertNotIn('imageStore',s)
            self.assertNotIn('texture',s)
            self.assertIn('!v4_valid',s)
            self.assertEqual(s.count('colour_at('),4)
            self.assertEqual('seen_at('in s,k=='bridge')
if __name__=='__main__':unittest.main()

import unittest,numpy as np
import slopefamily as f
class Family(unittest.TestCase):
    def test_monotone(self):
        x,p,q=np.random.default_rng(933).uniform(.02,.98,size=(3,8192,3))
        names,M=f.features(x,p,q)
        self.assertEqual(len(names),130)
        self.assertEqual(len(set(names)),130)
        for i in range(3):
            N=f.features(x,p,q+np.eye(3)[i]/255.)[1]
            np.testing.assert_array_equal(N[:,:40],M[:,:40])
            self.assertTrue((N[:,40:]>=M[:,40:]-1.e-15).all())
    def test_residual(self):
        m=f.read('slopefamily')
        f.verify(m)
        self.assertGreater(m['minimum'],.27)
        self.assertLess(max(m['normal']),-.06)
    def test_corrupt(self):
        for k in ('coeff','normal','minimum','units','terms'):
            d=f.read('slopefamily')
            if k=='minimum':d[k]-=.01
            elif k=='terms':d[k][0]='wrong'
            else:d[k][0]+=1
            with self.assertRaises(AssertionError):f.verify(d)
if __name__=='__main__':unittest.main()

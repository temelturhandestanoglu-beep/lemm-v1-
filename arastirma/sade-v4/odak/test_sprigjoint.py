import unittest
import numpy as np
import sprigjoint as j
class Coupled(unittest.TestCase):
    def test_unmodified(self):
        prior=j.read('stylepair')
        a,v=j.system(prior)
        w=j.sc.weight()
        u=np.r_[w,1.]
        z=prior['trials']['signed']['no_loss'][-1]
        np.testing.assert_allclose(a@u@u,z['violations'][0],rtol=0.,atol=1.e-9)
        self.assertEqual(v,z['labels'])

    def test_tightness(self):
        r=np.random.default_rng(98).normal(size=(7,15))
        d=j.penalty(r)
        self.assertTrue(np.all(d>=0.))
        np.testing.assert_allclose(r[0]+d,r.max(0),rtol=0.,atol=1.e-12)

    def test_masks(self):
        for count in (1,8,14,16):
            d=j.constraint(count)
            self.assertEqual(d.shape,(count+6,))
            self.assertEqual(int(d[-1]),21)
            self.assertEqual(int(d[0]),0)

if __name__=='__main__':unittest.main()

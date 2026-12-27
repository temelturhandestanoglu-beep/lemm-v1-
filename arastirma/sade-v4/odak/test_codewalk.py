import unittest,numpy as np
import codewalk as c

class Endpoints(unittest.TestCase):
    def test_identity(self):
        g=c.inspect(np.arange(256)[None,:])
        self.assertEqual(g['changed'],0)
        self.assertEqual(g['excess'],0)
    def test_return(self):
        y=np.arange(256)
        y[50:147]+=2
        y[147:209]-=3
        g=c.inspect(y[None,:])
        self.assertEqual((g['changed'],g['excess'],g['deficit'],g['minimum']), (1,5,5,5))
        self.assertEqual(g['steps'],2)
    def test_bad_end(self):
        with self.assertRaises(AssertionError):c.inspect(np.arange(256)[None,:]+1)
    def test_unseen(self):
        x,p,q=c.samples()
        self.assertTrue(np.all((p>=0.)&(p<=1.)))
        self.assertEqual(q.shape,(64,3))
        np.testing.assert_array_equal(x,c.samples()[0])
if __name__=='__main__':unittest.main()

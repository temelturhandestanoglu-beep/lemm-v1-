import unittest
import numpy as np
import fieldscore as s

class Signals(unittest.TestCase):
    def test_dark(self):
        q=np.full((8,8,3),.125)
        y=q+.03125
        r=s.measure(q,y,q)
        self.assertEqual(r['detail'],0.)
        self.assertEqual(r['silent'],64)
        self.assertEqual(r['defined'],0)
        self.assertEqual(r['reverse'],0)
        self.assertEqual(r['mae'],255./32.)
        self.assertEqual(r['rms'],255./32.)
        g=s.measure(y,y,q)
        self.assertEqual(g['rms'],0.)
        self.assertAlmostEqual(g['cosine_sum'],64.)
        self.assertEqual(s.measure(q-.03125,y,q)['reverse'],64)

    def test_zero(self):
        q=np.full((8,8,3),.125)
        r=s.measure(q,q,q)
        self.assertEqual(r['zero'],64)
        self.assertEqual(r['silent'],0)
        self.assertEqual(r['defined'],0)
        self.assertEqual(r['cosine_sum'],0.)

    def test_detail(self):
        q=np.full((8,8,3),.25)
        y=q+(np.indices((8,8)).sum(0)%2)[...,None]*.25
        r=s.measure(y,q,q)
        self.assertAlmostEqual(r['detail'],255./4.)
        self.assertEqual(r['peak'],255./4.)

    def test_centres(self):
        a=np.arange(64*64*3).reshape(64,64,3)
        self.assertEqual(s.centre(a).shape,(56,56,3))
        np.testing.assert_array_equal(s.centre(a),a[4:-4,4:-4])

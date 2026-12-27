import unittest
import numpy as np
import character as c


class Character(unittest.TestCase):
    def test_exact_five(self):
        x = np.full((6,7),2550000,dtype='i4')
        np.testing.assert_array_equal(c.contrast(x),np.zeros((2,3)))
        x[4,5] = 0
        self.assertAlmostEqual(c.contrast(x)[1,1],float(np.std(x[1:6,1:6]/10000.)))
        self.assertEqual(c.contrast(x)[0,0],0.)

    def test_dimming_and_reversal(self):
        x = np.full((6,7,3),40,dtype='u1')
        for k in (0,1,-1,2):
            z = c.summary(c.totals(x,x+8,(40+4*k)*np.ones_like(x))['shadow'])
            self.assertEqual(z['aligned'], k/2)
            self.assertEqual(z['norm_ratio'],abs(k/2))
            self.assertEqual(z['erased'],6*int(k==0))
            self.assertEqual(z['under_half'],6*int(k==0))
            self.assertEqual(z['opposite'],6*int(k<0))

    def test_rich_colour_axis(self):
        x = np.tile(np.uint8([100,50,50]),(5,5,1))
        y = np.tile(np.uint8([100,60,40]),(5,5,1))
        r = c.summary(c.totals(x,x,y)['rich'])
        self.assertEqual(r['aligned_delta'],0.)
        self.assertGreater(r['offaxis_delta'],0.)
        self.assertGreater(r['chroma_delta'],0.)
        self.assertIsNone(r['aligned'])
        self.assertEqual(r['novel'],1)

    def test_edge_extremum(self):
        x = np.zeros((5,5,3),dtype='u1')
        x[:,2] = 43
        x[:,3:] = 75
        y = x.copy()
        y[:,2] = 78
        rows = c.totals(x,x,y)
        self.assertEqual(rows['edge']['n'],1)
        self.assertEqual(rows['edge']['new_extremum'],1)
        self.assertEqual(rows['edge']['source_span'],75.)

    def test_zones_and_new_black(self):
        x = np.full((5,5,3),4,dtype='u1')
        rows = c.totals(x,x+2,np.zeros_like(x))
        self.assertEqual(rows['black']['new_black'],1)
        self.assertEqual(rows['shadow']['n'],0)
        self.assertIsNone(c.summary(rows['rich'])['chroma_delta'])

    def test_raw_identity(self):
        rng = np.random.default_rng(13)
        x, y = rng.integers(0,256,(2,18,23,3),dtype='u1')
        for r in c.totals(x,y,y).values():
            z = c.summary(r)
            self.assertEqual(z['retreat_fraction'] or 0,0)
            self.assertTrue(z['aligned'] in (None,1.))
            self.assertEqual(z['extra_clip'],0)

    def test_large_equal_norm(self):
        x = np.zeros((5,5,3),dtype='u1')
        r = c.totals(x,x+1,x+1)['all']
        a = 201326594
        r.update(dot=float(a),ref_sq=float(a),test_sq=float(a))
        self.assertEqual(c.summary(r)['off_reference_rms'],0.)

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            c.evidence('small','2','S0','v3','../nonexistent.json')
        with self.assertRaises(ValueError):
            c.evidence('small','1','S0','aralik')


if __name__ == '__main__':
    unittest.main()

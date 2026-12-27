import unittest
import numpy as np
import quality as q

class MotionMeasures(unittest.TestCase):
    def test_identity(self):
        x=q.matched.pattern()[0][0].astype('u1')
        record=q.frame(x,x)
        self.assertTrue(record['exact'])
        self.assertIsNone(record['psnr_db'])
        for k in ('mae','rmse','de00','edge_mae','peak','local_contrast_mae'):
            self.assertEqual(record[k],0)
        self.assertEqual(record['ms_ssim'],1)

    def test_signed_difference(self):
        x=q.matched.pattern()[0][0].astype('u1')
        y=x.copy()
        y[10,12:14,0]-=25
        r=q.frame(x,y)
        self.assertEqual(r['peak'],25)
        self.assertEqual(r['peak_yx'],[10,12])
        self.assertAlmostEqual(r['rmse']**2,2*625/x.size)
        self.assertGreater(r['de00'],0)

    def test_moving_coordinates(self):
        x,m=q.matched.pattern()
        y=x.copy()
        y[m]+=1
        result=q.measure(x.astype('u1'),y.astype('u1'))
        self.assertEqual(result['moving_object_step_error'],0)
        self.assertEqual(result['static_step_error'],0)
        self.assertEqual(result['opening_error'],0)
        self.assertGreater(result['rmse'],0)

import runpy,unittest
from pathlib import Path

class EmptyPeak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module=runpy.run_path(str(Path(__file__).with_name('glintlock.py')))
    def test_two_cohorts(self):
        d=self.module['read']('glint_lock')
        self.assertEqual(self.module['empty'](d),[0,0,0,2,12,24,7])
        self.assertEqual(self.module['empty'](self.module['read']('glint')),[0,0,0,4,12,24,7])
        self.module['check'](d)
    def test_bad_address(self):
        d=self.module['read']('glint_lock')
        d['peaks']['fp16_rgb8']['off2_steps']['new_step'][0][3]=4
        with self.assertRaises(AssertionError):self.module['check'](d)
    def test_bad_old_measurement(self):
        d=self.module['read']('glint_lock')
        d['peaks']['fp16_rgb8']['off2_steps']['new_step_growth'][1][0]+=1
        with self.assertRaises(AssertionError):self.module['check'](d)
    def test_bad_count(self):
        d=self.module['read']('glint_lock')
        list(d['cases'].values())[2]['fp16_rgb8']['off2']['new_step'][-2]=0
        with self.assertRaises(AssertionError):self.module['check'](d)

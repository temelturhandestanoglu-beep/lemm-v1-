import importlib.util,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('profile135',Path(__file__).resolve().parents[1]/'tools/nr-profile-135.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Profile(unittest.TestCase):
 def test_empty_is_unknown(self):
  s=m.summarize('');self.assertEqual(s['records'],0);self.assertFalse(s['gpu_verified']);self.assertNotIn('fps',s)
 def test_rolling_max_is_not_sampled_fps(self):
  s=m.summarize('NR-TIMING-135 ctx=1 intervalN=240 intervalP95Ms=18 intervalMaxMs=50 waitMaxUs=41000 recordMaxUs=2000 logDropped=7\nNR-TIMING-135 ctx=1 intervalN=240 intervalP95Ms=17 intervalMaxMs=40 waitMaxUs=31000 recordMaxUs=1000 logDropped=9\n')
  self.assertEqual(s['records'],2);self.assertEqual(s['max_reported']['waitMaxUs'],41000);self.assertEqual(s['log_dropped_last'],9);self.assertNotIn('fps',s)
 def test_bad_values_not_zero(self):
  s=m.summarize('NR-TIMING-135 ctx=1 intervalMaxMs=nan waitMaxUs=-5 recordMaxUs=inf\n');self.assertEqual(s['max_reported'],{})
if __name__=='__main__':unittest.main()

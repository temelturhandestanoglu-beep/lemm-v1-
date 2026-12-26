"""Numerical controls only, no hardware observations."""
import csv
import io
import unittest
from paired import HEADER,LEGS,analyze

def synthetic(src=33.,present=16.5,delay=74.0,n=1000,corrupt=None,separate=False):
    s=io.StringIO()
    writer=csv.writer(s);writer.writerow(HEADER)
    for r in (1,2,3):
        for key in LEGS:
            for j in range(n):
                t=[src,present,delay] if key=='v4' else [33,16.5,74]
                row=[r,key,'synthetic','test','a','run','small','2.00','2560x1440','2x','test','a',j,*t]
                if corrupt and key=='v4' and r==2 and j==9:row[corrupt[0]]=corrupt[1]
                if separate and j>=100:row[-1]=''
                if separate and j>=1000:row[-3]=''
                writer.writerow(row)
    s.seek(0)
    return analyze(s)
class Timing(unittest.TestCase):
    def test_equal(self):
        a=synthetic()
        self.assertEqual(a['status'],'no_observed_loss_in_sample')
        base=a['comparisons'][0]['v3a']
        self.assertAlmostEqual(base['present_fps'],2*base['render_fps'])
    def test_regressions(self):
        for key,value in [('src',33.01),('present',16.51),('delay',74.01)]:
            self.assertEqual(synthetic(**{key:value})['status'],'regression_observed')
    def test_wrong(self):
        for case in [('fg','off'),('model','x'),('frame',3),('input_to_light_ms',''),('render_ms','NaN')]:
            with self.assertRaises(ValueError):synthetic(corrupt=(HEADER.index(case[0]),case[1]))
        with self.assertRaises(ValueError):synthetic(n=999)
    def test_mixed_streams(self):
        r=synthetic(n=2000,separate=True)
        self.assertEqual(r['samples']['1-v4'],[1000,2000,100])
        self.assertEqual(r['status'],'no_observed_loss_in_sample')
    def test_spike(self):
        a=synthetic(corrupt=(HEADER.index('render_ms'),300))
        self.assertIn('render_low_1',a['comparisons'][1]['worse_than_both'])
if __name__=='__main__':unittest.main()

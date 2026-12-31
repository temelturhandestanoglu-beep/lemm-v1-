"""Regression on numeric game archives and all frozen student weights."""
import unittest
from pathlib import Path
from screen import acquire,analyse,decisions

HERE=Path(__file__).resolve().parent


class Decisions(unittest.TestCase):
    def test_paired(self):
        for name in ('p01','p06','p07m','p12','p13n','p17'):
            with self.subTest(name=name):
                base=HERE/(name+'.json.gz')
                model=acquire.ROOT/('s32/next/pixel/models/'+name+'.lnr')
                r=analyse.read_report(base,model)
                self.assertEqual(r['frames'],30 if name=='p07m' else 18)
                self.assertEqual(r['label'],name)
                rows=decisions.read(base)
                for mode,col in rows.items():
                    self.assertEqual(col['all']['n'],9)
                    self.assertAlmostEqual(col['all']['total_X'],-r['limits']['delta'][
                        'Taa_X' if mode=='normal' else 'T'])
                    self.assertAlmostEqual(col['all']['decision_T'],
                        sum(col[key]['decision_T'] for key in acquire.STANDARD)/3)
                    self.assertLessEqual(abs(col['all']['decision_T']-col['all']['total_mean']),
                        col['all']['live_vs_cpu']+1e-12)
                    self.assertLessEqual(col['all']['good']+col['all']['bad'],1+1e-12)


if __name__=='__main__':unittest.main()

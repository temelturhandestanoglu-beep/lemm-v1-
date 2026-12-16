"""Synthetic first-use ordinals only. Network-free, no compiler required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_seed_trial import row
import third_trial as tt


def oracle(inputs):
    return [tt.st.reference(x) for x in inputs]


class ThirdTrial(unittest.TestCase):
    def test_early_overflow_rejects_only_that_arm(self):
        source = [row(i,3,graphics=bool(i%2)) for i in range(1,35)]
        target = [row(34,10),row(1,4,True)]
        report = tt.direction(source,target,oracle)
        self.assertEqual(report['early_skip'],'over_32')
        self.assertEqual(report['source_early'],34)
        self.assertEqual(set(report['plans']),{'time','mixed'})
        self.assertTrue(report['identical_order'])
        self.assertEqual(report['plans']['mixed']['slots'],32)
        self.assertEqual(report['plans']['mixed']['post0_matches'],1)
        self.assertEqual(report['post0_delta'],dict(win=0,tie=96,loss=0))

    def test_no_positive_target_is_not_a_perfect_hit(self):
        source = [row(1,0),row(2,61,True),row(3,410)]
        target = [row(2,0,True),row(3,301)]
        r = tt.direction(source,target,oracle)
        self.assertEqual(r['early_skip'],'empty')
        self.assertEqual(r['target_post0'],0)
        self.assertEqual(r['plans']['time']['post0_matches'],0)
        self.assertIsNone(r['post0_delta'])
        example = r['plans']['time']['sample'][30]
        self.assertEqual((example['zero'],example['post0'],example['unused']),(1,0,1))

    def test_frozen_disagreement_and_identity(self):
        source = [row(i,62) for i in range(1,33)]+[row(33,80,True),row(34,0)]
        target = [row(33,251,True),row(1,0),row(2,220,True),row(34,5)]
        r = tt.direction(source,target,oracle)
        self.assertEqual((r['target_post0'],r['target_graphics']),(3,2))
        self.assertFalse(r['identical_order'])
        self.assertEqual(r['post0_delta'],dict(win=72,tie=24,loss=0))
        sample = r['plans']['mixed']['sample']
        self.assertEqual((sample[30]['graphics'],sample[30]['early']),(1,0))
        self.assertEqual(sample[90]['started'],0)
        self.assertEqual(r['plans']['time']['sample'][30]['post0'],0)

    def test_masks_and_boundaries(self):
        rows = [row(1,60,True),row(2,61),row(3,300,True),row(4,301)]
        r = tt.direction(rows,rows,oracle)
        self.assertIsNone(r['early_skip'])
        self.assertEqual(r['plans']['early']['slots'],1)
        self.assertEqual(r['plans']['early']['post0_matches'],1)
        s = r['plans']['mixed']['sample'][30]
        self.assertEqual((s['early'],s['post0'],s['graphics'],s['unused']),(1,3,2,1))

    def test_third_frame_burst_and_separate_late_denominator(self):
        source = [row(k,3) for k in range(1,35)]
        def burst(zero_key):
            target = [row(k,0 if k==zero_key else 3) for k in range(1,33)]
            return tt.direction(source,target+[row(80,61),row(81,300)],oracle)
        # With 250 ms lead, six jobs finish before frame zero. An opening
        # request consumes one of them only when it falls in that prefix.
        self.assertEqual(burst(1)['plans']['time']['lead_post0'][250],11)
        r = burst(16)
        self.assertEqual((r['target_zero'],r['target_early'],r['target_post0']),(1,31,33))
        t = r['plans']['time']
        self.assertEqual(t['post0_ordinals'],{3:31})
        self.assertEqual(t['lead_post0'],{0:0,250:12,500:23,1000:31})
        self.assertEqual(t['lead_graphics'],{0:0,250:0,500:0,1000:0})

    def test_no_source_after_zero(self):
        r = tt.direction([row(1,0)],[row(1,41)],oracle)
        self.assertEqual((r['cases'],r['plans']),(0,{}))
        self.assertEqual(r['time_mixed_skip'],'no_source_after_zero')

    def test_failure_not_silently_dropped(self):
        a = [row(1,5)]
        for bad in (lambda rows: [], lambda rows: [(0,0,0)]*len(rows)):
            with self.assertRaises(ValueError):
                tt.direction(a,a,bad)
        for x,y in ((a,a+a),(a+a,a)):
            with self.assertRaises(ValueError):
                tt.direction(x,y,oracle)


if __name__=='__main__':
    unittest.main()

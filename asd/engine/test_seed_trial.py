from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from rogue_pair import Row
import seed_trial as st


def row(key,frame,graphics=False,binds=1):
    return Row('graphics' if graphics else 'compute',key,bytes([key])*32,frame,binds,frozenset())


class MixedSeed(unittest.TestCase):
    def test_freeze_early_then_add_later_graphics(self):
        a=[row(0,0),row(1,1),row(2,61),row(3,99,True),
           row(4,1,True,12),row(5,61,True),row(6,60)]
        expected=[4,1,6,5,3,2]
        for n in (1,2,4,6,32):
            self.assertEqual([k[1] for k in st.mixed(a,n)],expected[:n])
        with self.assertRaises(ValueError):
            st.mixed(a,33)

    def test_no_posthoc_reorder(self):
        a=[row(1,4),row(2,630,True),row(3,633,True)]
        b=[row(1,6),row(2,4,True),row(3,290,True)]
        c=[row(1,4),row(2,380,True),row(3,1,True),row(7,2)]
        def planned(target):
            sample, masks=next(st.cases(a,target,"mixed"))
            self.assertEqual(sample[:7],[3,0,30,2,30,60,300])
            self.assertEqual(masks[2],6)
            return sample[7:]
        self.assertEqual(planned(b),[6,4,290])
        self.assertEqual(planned(c),[4,301,1])

    def test_time_boundary_and_pressure(self):
        # Earliest start is 200ms, completion at 208ms. A use at 208ms misses.
        self.assertEqual(st.reference([2,0,125,8,30,60,300,26,38]),(3,2,1))
        self.assertEqual(st.reference([2,0,125,8,90,60,300,26,38]),(0,0,0))
        self.assertEqual(st.reference([2,0,125,8,30,60,300,0,301]),(2,0,0))

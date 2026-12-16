"""The selected 32 states and all work limits must remain fixed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_seed_trial import row
import same_frame as sf


class SameFrame(unittest.TestCase):
    def test_keep_members_deadlines_and_tie_order(self):
        source=[row(1,0,True),row(2,1,False,120),row(3,2,True),row(4,2,False,2),
                row(5,2,True,10),row(6,2,True,10),row(7,3,True)]
        self.assertEqual(sf.permutation(source),[0,1,2,4,3,5])
        self.assertEqual(sf.permutation(source[::-1]),sf.permutation(source))

    def test_no_expansion_or_demand_leak(self):
        source=[row(i,3,i in (5,33)) for i in range(1,34)]
        perm=sf.permutation(source)
        self.assertEqual(perm,[4,0,1,2,3,*range(5,32)])
        for target in (source,source[::-1],[row(5,0),row(33,2)]):
            items=list(sf.st.cases(source,target,'time'))
            for inputs, masks in items:
                old=inputs.copy()
                new, bits=sf.reorder(inputs,masks,perm)
                self.assertEqual(old,inputs)
                self.assertEqual(new[:7],old[:7])
                self.assertEqual(new[7:],[old[i+7] for i in perm])
                self.assertEqual(bits[2],1)
                self.assertEqual(tuple(m.bit_count() for m in masks),tuple(m.bit_count() for m in bits))
            with self.assertRaises(ValueError):
                sf.reorder(inputs,masks,[0]*32)

    def test_identical_timing_and_grants_without_ties(self):
        source=[row(i,i,i%2) for i in range(1,38)]
        report=sf.compare(source,source,lambda rows:[sf.st.reference(a) for a in rows])
        self.assertEqual(report['fixed'],report['priority'])
        self.assertEqual(report['delta']['graphics'],{'tie':96})


if __name__=='__main__':
    unittest.main()

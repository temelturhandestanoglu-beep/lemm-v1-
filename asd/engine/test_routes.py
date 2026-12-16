from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import routes
from window import Gate, select

A, B, C = 63, 4032, 455  # C has three in common with each
ALL = tuple(range(12))


def predict(series, catalog=ALL):
    pred = routes.Transition(catalog)
    for mask in series:
        pred.observed(mask)
    return pred.candidates()


class RouteTests(unittest.TestCase):
    def test_warmup_and_unknown(self):
        self.assertEqual(predict([]), ALL[:6])
        self.assertEqual(predict([A,B]), ())
        self.assertEqual(predict([A,B,A]), ())
        self.assertEqual(predict([A,B,A,B]), ALL[:6])
        self.assertEqual(predict([A,B,A,B,A]), ALL[6:])
        self.assertEqual(predict([A,B,A,B,B]), ALL[6:])
        self.assertEqual(predict([A,C]), (0,1,2))

    def test_two_and_three_way_branches(self):
        self.assertEqual(predict([A,B,C]*2), ALL[:6])
        self.assertEqual(predict([A,B,A,C]*2), ALL[:6])
        self.assertEqual(predict([A,B,A,C]*2+[A]), ALL[6:])
        self.assertEqual(predict([A,B,A,C]*2+[A,B,A]), (0,1,2,6,7,8))

    def test_approved_only(self):
        self.assertEqual(predict([A,B]*3,(7,1,4,10)),(1,4))
        self.assertEqual(predict([A,B]*3,(7,1,7)),())
        self.assertEqual(predict([A,A],()),())
        for bad in [None,True,-1,0x1000,3,0x1f,0x7f]:
            with self.assertRaises(ValueError):
                predict([A,B,bad])
        for signals in [(False,True,True),(True,False,True),(True,True,False)]:
            self.assertEqual(select(predict([A,B]*3),Gate(),*signals), ())

    def test_bounded_and_break(self):
        p=routes.Transition(ALL)
        for mask in [A,B]*500:
            p.observed(mask)
        self.assertLessEqual(len(p.last),12)
        p.observed(C)
        self.assertFalse(set(p.candidates()) - {6,7,8})
        p.observed(C)
        self.assertEqual(p.candidates(),(0,1,2,6,7,8))

    def test_forward_only_prefix(self):
        for key, seq in routes.cases().items():
            f=routes.Transition(ALL)
            for i,route in enumerate(seq):
                self.assertEqual(f.candidates(),predict([routes.mask(name) for name in seq[:i]]))
                f.observed(routes.mask(route))

    def test_reproducible_controls(self):
        for name,seq in routes.cases().items():
            r=routes.trace(seq, routes.Transition)
            if name=='flip':
                self.assertGreaterEqual(r[0],54)
                self.assertLessEqual(r[1],6)
            if name=='match':
                self.assertEqual(r,(72,0))
            self.assertLessEqual(sum(r),6*len(seq))

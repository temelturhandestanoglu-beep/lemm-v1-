"""Evidence for the optional profile match, independent of target order."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_seed_trial import row
import rolling_trial as rt


class Opening(unittest.TestCase):
    def test_overlap(self):
        s={1,2,3,4}
        self.assertTrue(rt.similar(s,{1,2,3}))
        self.assertFalse(rt.similar(s,{1,2,3,5}))
        self.assertFalse(rt.similar(set(),set()))
        self.assertFalse(rt.similar(s,set()))
        self.assertFalse(rt.similar(set(),s))

    def test_replenishment_at_or_after_opening_only(self):
        s=[row(0,0)]+[row(i,200) for i in range(1,45)]
        order=rt.forecast(s)
        a=rt.rolling(order,s,1000,30,8,30,opening={s[0].identity})
        self.assertEqual(a['started'],32)  # all occupied
        target=[s[0]]+[row(i,0) for i in range(1,17)]+[row(i,250) for i in range(17,45)]
        opening={r.identity for r in target if r.first==0}
        self.assertEqual(rt.rolling(order,target,1000,30,8,30,opening=opening)['started'],44)
        # Row zero alone is not a similar enough opening.
        self.assertEqual(rt.rolling(order,target,1000,30,8,30,opening={s[0].identity})['started'],32)
        # Owned slots cannot justify a match to the opening frame.
        rest=target[17:]
        r=rt.rolling(order,rest,1000,30,8,30,owned=opening,opening=opening)
        self.assertEqual(r['started'],16)
        self.assertEqual(r['post0'],16)

    def test_prior_tickets_not_skipped(self):
        order=rt.forecast([row(i,50) for i in range(1,38)])
        target=[row(i,30) for i in range(1,38)]
        # A future frame cannot retroactively release candidates after 32.
        self.assertEqual(rt.rolling(order,target,0,30,8,30,opening=set())['started'],32)
        self.assertEqual(rt.rolling(order,target,0,30,8,30)['started'],32)
        before=rt.rolling(order,target,0,30,8,30,owned={order[0][0]},opening=set())
        self.assertEqual(before['started'],31)

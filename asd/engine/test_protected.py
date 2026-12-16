from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rolling_trial as rt
from test_rolling_trial import windows
from test_seed_trial import row


class Protected(unittest.TestCase):
    def test_late_graphics_can_shift_to_opening(self):
        source=[row(1,3),row(2,630,True)]
        target=[row(1,3),row(2,4,True)]
        self.assertEqual(rt.rolling(rt.forecast(source),target,500,30,8,30)['graphics'],0)
        order=rt.protected(source,8)
        self.assertEqual(order,((source[0].identity,60),(source[1].identity,60)))
        self.assertEqual(rt.rolling(order,target,500,30,8,30,opening=set())['graphics'],1)

    def test_preserve_admission_window_for_initial_choices(self):
        source=[row(1,3)]
        target=[row(1,59)]
        args=(target,0,30,8,30)
        self.assertEqual(rt.rolling(rt.forecast(source),*args)['started'],0)
        self.assertEqual(rt.rolling(rt.protected(source,0),*args)['post0'],1)

    def test_no_duplicates_or_unbounded_submission(self):
        source=[row(i,60 if i<=30 else 120) for i in range(1,61)]+[row(62,404,True),row(65,0)]
        for extra in (0,8,32,None):
            order=rt.protected(source,extra)
            self.assertEqual(len(order),min(61,32+extra) if extra is not None else 61)
            self.assertEqual(tuple(k for k,f in order[:32]),rt.st.mixed(source,32))
            self.assertEqual(len(set(k for k,f in order)),len(order))
            args=order,source,500,30,8,30
            self.assertEqual(rt.rolling(*args),windows(*args))
            self.assertEqual(rt.rolling(*args,opening=set()),windows(order[:32],*args[1:]))
        for extra in (-1,1.5,True,'32'):
            with self.assertRaises(ValueError):
                rt.protected(source,extra)


if __name__=='__main__':
    unittest.main()

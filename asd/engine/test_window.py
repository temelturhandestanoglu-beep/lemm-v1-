from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from window import Gate, forecast, select
import window

class HistoryTests(unittest.TestCase):
    def test_prior_only(self):
        h=window.History(tuple(range(12)))
        self.assertEqual(h.candidates(),tuple(range(6)))
        h.observed(0xfc0)
        self.assertEqual(h.candidates(),tuple(range(6)))
        h.observed(0xfc0)
        self.assertEqual(h.candidates(),tuple(range(6,12)))
        h.observed(0x03f)
        self.assertEqual(h.candidates(),())
        h.observed(0x03f)
        self.assertEqual(h.candidates(),tuple(range(6)))

    def test_only_eligible_in_rank_order(self):
        h=window.History((4,2,1,3,8,7,10))
        h.observed(0x03f)
        h.observed(0x0fc)
        self.assertEqual(h.candidates(), (4,2,3))
        self.assertEqual(window.History(()).candidates(), ())
        for bad in [(1,1),(0,12),(True,),(-1,)]:
            self.assertFalse(window.History(bad).candidates())
        for bad in [True,0,-1,0xffff,0x103e,0x7f,0.0]:
            with self.assertRaises(ValueError):
                h.observed(bad)
        self.assertEqual(h.candidates(),(4,2,3))

    def test_changing_context_and_pressure(self):
        a=window.History(tuple(range(12)))
        a.observed(0xfc0)
        a.observed(0xfc0)
        b=window.History(tuple(range(12)))
        self.assertNotEqual(a.candidates(),b.candidates())
        self.assertFalse(select(a.candidates(),Gate(),True,False,True))
        self.assertFalse(select(a.candidates(),Gate(),True,True,False))
        self.assertFalse(select(a.candidates(),Gate(),False,True,True))

class Window(unittest.TestCase):
    def test_time_floor(self):
        # Measurements are the most recent comparable requests, never the future scene.
        self.assertFalse(forecast([], [1,1,1]))
        self.assertFalse(forecast([10,10], [1,1,1]))
        self.assertFalse(forecast([10,10,0], [1,1,1]))
        self.assertFalse(forecast([10,10,9], [1,1,-1]))
        self.assertFalse(forecast([True]*3, [1]*3))
        self.assertFalse(forecast([100,90,150], [62,68,74]))
        self.assertTrue(forecast([100,100,100], [80,75,74]))
        self.assertFalse(forecast([500,500,19], [16,16,16]))

    def test_feedback(self):
        g=Gate()
        for _ in range(2):
            self.assertTrue(g.begin(True,True,True))
            g.end(6,0,0)
        for _ in range(3):
            self.assertFalse(g.begin(True,True,True))
        self.assertTrue(g.begin(True,True,True))
        g.end(4,3,1)
        self.assertFalse(g.begin(True,True,True))
        for _ in range(2):
            self.assertFalse(g.begin(True,True,True))
        for _ in range(12):
            self.assertTrue(g.begin(True,True,True))
            g.end(6,3,0)
        for bad in [(3,3,1),(2,3,0),(-1,0,0),(7,6,0)]:
            with self.assertRaises(ValueError):
                g.end(*bad)

    def test_scope(self):
        for enabled in [(True, False, True),(True,True,False),(False,True,True)]:
            self.assertFalse(Gate().begin(*enabled))
        self.assertEqual(select([],Gate(),True,True,True), ())
        self.assertEqual(select([2,2],Gate(),True,True,True), ())
        self.assertEqual(select([1,12],Gate(),True,True,True), ())
        self.assertEqual(select([True],Gate(),True,True,True), ())
        self.assertEqual(select(list(range(12)),Gate(),True,True,True), tuple(range(6)))

if __name__=='__main__':
    unittest.main()

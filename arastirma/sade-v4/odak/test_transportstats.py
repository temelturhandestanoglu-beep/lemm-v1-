import unittest
import transportstats as t
import transport25
from summary import read

class Test(unittest.TestCase):
    def test_methods(self):
        s=t.bind(transport25)
        self.assertEqual(s.names,('V3','aspen','plum','odds','curve','bridge'))
        self.assertNotEqual(t.w.NAMES,s.names)
    def test_verify(self):
        s=t.bind(transport25)
        d=read('transportstats')
        self.assertTrue(s.verify(d))
        d['records']['base/flat/walk30']['scores']['curve']['all']['absolute'][1]+=1
        with self.assertRaises(AssertionError):s.verify(d)
    def test_variance(self):
        s=t.bind(transport25)
        d=read('transportstats')
        d['differences']['alt/flat/walk60']['bridge']['outside']=2
        with self.assertRaises(AssertionError):s.verify(d)

import unittest
from summary import read
import weightstats as s
import centerstats as old


class TestStats(unittest.TestCase):
    def test_independent(self):
        self.assertEqual(s.NAMES,('V3','aspen','plum','constant','residual','variance'))
        self.assertEqual(old.NAMES,('V3','aspen','plum','sum','balance','coupled'))
        self.assertIsNot(s.analyse.__globals__,old.analyse.__globals__)

    def test_records(self):
        self.assertTrue(s.verify(read('weightstats')))

    def test_corrupt(self):
        doc=read('weightstats')
        doc['records']['alt/dark/walk30']['edges']['x']['groups']['early']['stats']['variance']['dot'][0]+=1
        with self.assertRaises(AssertionError):s.verify(doc)


if __name__=='__main__':
    unittest.main()

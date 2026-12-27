import unittest
import nextmatrix26 as n
from summary import read


class Test(unittest.TestCase):
    def test_distinct(self):
        self.assertFalse(n.m.SERIES.keys()&n.EXTRA.keys())
        with self.assertRaises(KeyError):n.collect('rb26c')
        self.assertEqual(tuple(n.m.SERIES),('rb26b','rb26c'))

    def test_source(self):
        for group,items in n.EXTRA.items():
            for family,names in items.items():
                src=__import__(family)
                self.assertEqual(src.NAMES,('plum',*names))
                self.assertEqual(len(set(names)),3)

    def test_previous(self):
        for group in n.m.SERIES:
            for path,pin in read(group+'_matrix')['sources'].items():
                self.assertEqual(n.sha(n.D/path),pin)
if __name__=='__main__':unittest.main()

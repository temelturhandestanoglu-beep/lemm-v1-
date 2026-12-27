"""Do not accept mixed drivers, a mutated replay or unpinned programs."""
import unittest
from fitmatched import verify,read

class Matched(unittest.TestCase):
    def setUp(self):
        self.doc=read('fitmatched')

    def test_clean(self):
        result=verify(self.doc)
        self.assertEqual(sum(c['n'] for c in self.doc['comparisons'].values()),192)
        self.assertEqual(len(result['paired']),44)

    def test_driver(self):
        self.doc['flat']['device']=read('returnflat')['device']
        with self.assertRaises(AssertionError):verify(self.doc)

    def test_changed_row(self):
        row=self.doc['main']['log']['base']
        i=next(i for i,v in enumerate(row) if v.startswith('AROW ')and v.split()[3]=='V3')
        row[i]+='0'
        with self.assertRaises(AssertionError):verify(self.doc)

    def test_spirv(self):
        self.doc['flat']['generated']['larch/v.spv']='changed'
        with self.assertRaises(AssertionError):verify(self.doc)

    def test_intervention(self):
        row=self.doc['flat']['log']['alt']
        i=next(i for i,v in enumerate(row) if v.startswith('RROW ') and v.split()[3]=='paired')
        row[i]+='0'
        with self.assertRaises(AssertionError):verify(self.doc)

if __name__=='__main__':unittest.main()

import unittest
from summary import read
from transportstats import bind
import shared25 as s

class Equivalence(unittest.TestCase):
    def test_all_pairs(self):
        doc=read('shared25stats')
        self.assertTrue(bind(s).verify(doc))
        count=0
        for method,(name,alias) in s.REF.items():
            before=read(name)
            for k,r in doc['records'].items():
                orig=before['records'][k]
                self.assertEqual(orig['sha'][alias],r['sha'][method])
                self.assertEqual(orig['scores'][alias],r['scores'][method])
                count+=36*r['n']
        self.assertEqual(count,22492944)

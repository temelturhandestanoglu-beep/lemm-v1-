import unittest
import shared25 as q

class Shared(unittest.TestCase):
    def test_shared(self):
        from pathlib import Path
        from summary import read
        # Check the template without requiring local shader dumps.
        self.assertEqual(q.NAMES,('plum','span','joint','loop'))
        for k in q.NAMES[1:]:
            self.assertIn(q.REF[k][1],read(q.REF[k][0])['records']['base/flat/walk30']['sha'])
    def test_bad_substitution(self):
        with self.assertRaises(ValueError):
            q.merge('alien')
    def test_distinct(self):
        self.assertNotEqual(q.r.NAMES,q.NAMES)
        self.assertEqual(q.r.NAMES,('plum','cadence','reach','witness'))
if __name__=='__main__':unittest.main()

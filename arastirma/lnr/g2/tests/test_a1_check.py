"""Tiny failure controls, independent of checkout, compiler or old measurements."""
import unittest

import numpy as np

from a1_check import _matrix, _statistics, _tree


class FrozenA1(unittest.TestCase):
    def test_reject_modes_duplicates_and_work(self):
        def item(name, mode="100644"):
            return f"{mode} blob {'1'*40}\t{name}\0".encode()
        self.assertEqual(_tree(item("notes.txt")), {"notes.txt":"1"*40})
        for encoded in (item("a", "120000"),item("a","100755"),item("../x"),
                        item("g2/.work/temp"),item("p")+item("p")):
            with self.assertRaises(ValueError):
                _tree(encoded)

    def test_color_identity(self):
        x = np.arange(12, dtype="f").reshape(4,3)
        self.assertEqual(_matrix(x), _matrix(x.astype(">d")))
        self.assertNotEqual(_matrix(x), _matrix(x+1))
        for bad in (x.T, x*np.nan):
            with self.assertRaises(ValueError):
                _matrix(bad)

    def test_expected_old_diagnostic_and_negative_controls(self):
        rows = [[.03606417,.01306807,.01195261]]*6
        rows += [[.03606417,.01306807,.00995261],[.03606417,.01306807,.01395261]]
        self.assertEqual(_statistics(rows)["wins"], 7)
        for invalid in (rows[:-1], rows[:1]*8, np.asarray(rows)+.001):
            with self.assertRaises(ValueError):
                _statistics(invalid)

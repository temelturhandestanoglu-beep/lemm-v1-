"""Offline controls for the pinned program catalog."""
from random import Random
import unittest

import phase28 as ae


class CatalogTests(unittest.TestCase):
    def test_profile(self):
        profile = ae.profile()
        rng = Random(28)
        self.assertEqual(len(profile),25)
        for col in (3,4):
            wanted = tuple(row[col] for row in profile)
            for _ in range(200):
                self.assertEqual(ae.recognize(profile,rng.sample(wanted,25)),col)
            for i in range(25):
                for repl in (profile[i][7-col],wanted[(i+1)%25],'0'*64):
                    with self.assertRaises(ValueError):
                        ae.recognize(profile,wanted[:i]+(repl,)+wanted[i+1:])
            for extra in (wanted[1:],wanted+wanted[:1]):
                with self.assertRaises(ValueError):
                    ae.recognize(profile,extra)

    def test_damage(self):
        raw = ae.MANIFEST.read_bytes()
        for i in range(len(raw)):
            with self.assertRaises(ValueError):
                ae.parse(raw[:i]+bytes([raw[i]^1])+raw[i+1:])


if __name__ == '__main__':
    unittest.main()

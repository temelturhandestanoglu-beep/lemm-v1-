"""Small process-independent controls for the AD transfer path."""
from hashlib import sha256
from random import Random
import unittest

import phase27 as ad


class TransferTests(unittest.TestCase):
    def test_link(self):
        rng = Random(2742)
        full = tuple(rng.randbytes(96) for _ in range(25))
        clean = tuple(rng.randbytes(64) for _ in range(25))
        profiles = tuple((a,sha256(b).digest()) for a,b in zip(full,clean))
        for _ in range(100):
            self.assertEqual(ad.bind(rng.sample(profiles,25),rng.sample(clean,25)),dict(zip(full,clean)))

        def reject(entries, blobs):
            with self.assertRaises(ValueError):
                ad.bind(entries,blobs)
        for i,(a,b) in enumerate(profiles):
            rest = profiles[:i]+profiles[i+1:]
            reject(rest,clean)
            reject(rest+(rest[0],),clean)
            reject(rest+((a,rest[0][1]),),clean)
            reject(rest+((rest[0][0],b),),clean)
            reject(profiles,clean[:i]+clean[i+1:]+(clean[i]+b'!',))
            reject(profiles,clean[:i]+clean[i+1:]+(clean[(i+1)%25],))

    def test_unsupported(self):
        from ab_plan import select
        with self.assertRaises(ValueError):
            select((b'x',),model=0x61)


if __name__ == '__main__':
    unittest.main()

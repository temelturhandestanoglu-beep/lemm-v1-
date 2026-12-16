"""Small process-independent controls for the AD transfer path."""
from hashlib import sha256
from random import Random
import unittest
from unittest.mock import patch

import phase27 as ad


class TransferTests(unittest.TestCase):
    def test_desktop_catalog(self):
        # Walk both pinned source tables without a download, compiler or Windows runner.
        class StopAtCompiler(Exception):
            pass
        with patch.object(ad,'kits',return_value=(None,None)), \
             patch.object(ad.ab_source,'init_folder',side_effect=StopAtCompiler):
            with self.assertRaises(StopAtCompiler):
                ad.desktop()
        names = sorted(n for n in ad.ab_source.FILES if n.endswith('.hlsl'))
        names.extend(n for n in ad.ab_gsource.FILES if n.endswith('.hlsl'))
        self.assertEqual([n[:-5] for n in names],ad.ORDER)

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

"""Phaseveil geliştirme tekrarı için aygıtsız sınamalar."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import rerun26 as r


class Replay(unittest.TestCase):
    def test_prior_and_selection(self):
        old = r.fixed()
        self.assertEqual(tuple(x['name'] for x in old), r.PRIOR)
        self.assertEqual(r.select(old), [old[0]])
        extra = [dict(name='example'), dict(name='example2')]
        self.assertEqual(r.select(old+extra), [old[0], *extra])
        for invalid in (old[::-1], old[:-1], old+[old[1]], old+[dict(name='../bad')],
                        [dict(old[0], source_sha256='0'*64), *old[1:]]):
            with self.assertRaises(ValueError):
                r.select(invalid)
        with self.assertRaises(ValueError):
            r.save_manifest([], 'unused', {'V3': 'different'})

    def test_manifest_rejected_after_edit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'manifest.json'
            val = r.R.write(path, r.fixed())
            path.write_text('[]')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                r.R.checked_manifest(path, val)

    def test_v3_required_in_both_arrays_and_log(self):
        with tempfile.TemporaryDirectory() as d:
            old, new = Path(d)/'old', Path(d)/'new'
            old.mkdir()
            new.mkdir()
            s = 'RROW sample counter V3 1\nAAGE sample counter V3 2\nAROW sample counter V3 3\n'
            (old/'base.txt').write_text(s)
            (new/'base.txt').write_text(s+'AROW sample counter example 4\n')
            ref = np.zeros((7, 2, 6, 9, 3), np.uint8)
            fresh = np.zeros((2, 2, 6, 9, 3), np.uint8)
            fresh[1] = 1

            def blocks(path, methods):
                yield 'sample/counter', ref if path.parent == old else fresh

            with patch.object(r.P, 'blocks', blocks):
                r.sentinel(old, new, 'base', ['V3', 'example'])
                fresh[0, 1, -1, -1, -1] = 1
                with self.assertRaisesRegex(ValueError, 'V3 bytes'):
                    r.sentinel(old, new, 'base', ['V3', 'example'])
                fresh[0] = 0
                (new/'base.txt').write_text(s.replace('V3 3', 'V3 0'))
                with self.assertRaisesRegex(ValueError, 'V3 measurement'):
                    r.sentinel(old, new, 'base', ['V3', 'example'])

    def test_scoring_preserves_earlier_losses(self):
        xyz = np.array([[x, y, 3] for y in range(5, 12) for x in range(8, 15)], dtype=np.int32)
        pixels = {k: np.zeros((2, 6, len(xyz), 3), np.uint8) for k in r.PRIOR}
        pixels['witness'][0, 2, 17, 0] = 32
        expected = r.S.analyse(xyz, pixels)
        pixels['synthetic'] = pixels['witness'].copy()
        pixels['synthetic'][0, 3, 20, 1] = 128
        rec = r.S.analyse(xyz, pixels)
        self.assertTrue(r.unchanged(expected, rec))
        for name in r.PRIOR:
            self.assertIn(name+'/synthetic', rec['contrasts'])
        self.assertGreater(rec['regressions']['synthetic']['new']['scene_colour'], 0)
        rec['contrasts']['V3/witness']['worst_chroma']['patch']['delta'] += 1
        self.assertFalse(r.unchanged(expected, rec))

    def test_parallel_capture_settings(self):
        cfg = dict(methods=[dict(name='V3')])
        envs = []

        def mocked(*args, env):
            envs.append(env)
            return 'synthetic\n'

        with tempfile.TemporaryDirectory() as d, patch.object(r.R, 'invoke', mocked), \
                patch.object(r.R, 'files', return_value={'trace':'mock'}), patch.object(r, 'sentinel') as check:
            outputs = r.capture(Path(d), Path(d), cfg)
            self.assertEqual(tuple(outputs), ('base', 'alt'))
            self.assertEqual(check.call_count, 2)
            self.assertEqual(len(envs), 2)
            for env in envs:
                self.assertEqual(env['LP_NUM_THREADS'], '1')
                self.assertEqual(env['NR_RDX_DIRECT_READBACK'], '1')
                self.assertFalse(any(k.startswith('NR_IL_') for k in env))


if __name__ == '__main__':
    unittest.main()

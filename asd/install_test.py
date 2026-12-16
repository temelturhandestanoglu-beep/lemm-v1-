"""Filesystem, rollback and profile tests. Local fixtures are inert ASCII, never SDK inputs."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import install_prepare as prep
import phase28 as ae


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))/'Test Türkçe'
        self.source = self.home/'source'
        self.stage = self.home/'stage'
        self.source.mkdir(parents=True)
        self.stage.mkdir()
        self.rows = ae.profile()
        self.blobs(3)
        for key, name in prep.SIGNATURES.items():
            (self.source/name).write_bytes(ae.stamp(key.encode()).encode())

    def synthetic(self):
        # Substitute only the three trust anchors in this test process. The
        # actual reader/assembler, shape, framing, final verification and file
        # operations remain unmodified. install_ci uses the original anchors.
        rows = [[a,b,c,ae.stamp(x.encode()),ae.stamp(y.encode())] for a,b,c,x,y in self.rows]
        roots = {k: ae.stamp(ae.stamp(k.encode()).encode()) for k in ae.ROOTS}
        batches = {3:'0e9b09d91e9573cca98658607596ba6f045f03f57e2c32064e0d8eb535cd02b2',
                   4:'f260933ee396e4ab812f8798122cbf0ea56ff94a9fe370285bac65b7fe776d0c'}
        self.enterContext(patch.object(ae, 'profile', return_value=rows))
        self.enterContext(patch.object(ae, 'ROOTS', roots))
        self.enterContext(patch.object(ae, 'BATCHES', batches))

    def blobs(self, col):
        for name, row in zip(prep.PROGRAMS, self.rows):
            (self.source/name).write_bytes(row[col].encode())

    def run_stage(self):
        return prep.prepare(self.home, 'ae-full', stage=True)

    def test_real_catalog_rejects_hashes_as_programs(self):
        with self.assertRaises(ValueError):
            self.run_stage()
        self.assertEqual(list(self.stage.iterdir()), [])

    def test_dry_run_and_reuse(self):
        self.synthetic()
        with patch.object(prep, 'NamedTemporaryFile', side_effect=AssertionError):
            self.assertEqual(prep.prepare(self.home, 'ae-full'), 'would-stage')
        self.assertEqual(list(self.stage.iterdir()), [])
        with self.assertRaises(FileNotFoundError):
            prep.consume(self.home, 'ae-full')
        self.assertEqual(self.run_stage(), 'staged')
        final, = self.stage.iterdir()
        before = prep.stamp(final.lstat())
        self.assertEqual(self.run_stage(), 'already-staged')
        self.assertEqual(prep.stamp(final.lstat()), before)
        self.assertEqual(ae.stamp(prep.consume(self.home, 'ae-full')), ae.BATCHES[3])

    def test_revisions_and_rollback(self):
        self.synthetic()
        self.run_stage()
        old = prep.consume(self.home, 'ae-full')
        self.blobs(4)
        with self.assertRaises(ValueError):
            prep.consume(self.home, 'ae-full')
        with self.assertRaises(ValueError):
            self.run_stage()
        self.assertEqual(prep.prepare(self.home, 'ae-strip', stage=True), 'staged')
        self.assertNotEqual(prep.consume(self.home, 'ae-strip'), old)
        self.blobs(3)
        self.assertEqual(self.run_stage(), 'already-staged')
        self.assertEqual(prep.consume(self.home, 'ae-full'), old)

    def test_unsupported_modes(self):
        self.synthetic()
        for bad in ('game.exe', 'ae-strip', '', None, '../', 'DX12', True):
            with self.assertRaises(ValueError):
                prep.prepare(self.home, bad, stage=True)
        for bad in ('False', 1, 0, None):
            with self.assertRaises(ValueError):
                prep.prepare(self.home, 'ae-full', stage=bad)
        for bad in (Path('.'), self.home/'..'/self.home.name):
            with self.assertRaises(ValueError):
                prep.prepare(bad, 'ae-full', stage=True)
        self.assertEqual(list(self.stage.iterdir()), [])

    def test_input_failure(self):
        self.synthetic()
        for name in sorted(prep.EXPECTED):
            path = self.source/name
            original = path.read_bytes()
            path.unlink()
            with self.assertRaises(ValueError):
                self.run_stage()
            path.write_bytes(original[:-1]+bytes([original[-1]^1]))
            with self.assertRaises(ValueError):
                self.run_stage()
            path.write_bytes(original)
        path = self.source/'0.bin'
        for bad in (b'', b'a'*31, b'x'*1048577, self.rows[0][4].encode(), self.rows[1][3].encode()):
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.run_stage()
        self.blobs(3)
        (self.source/'untrusted.psdb').touch()
        with self.assertRaises(ValueError):
            self.run_stage()
        self.assertEqual(list(self.stage.iterdir()), [])

    def test_link_and_directory(self):
        self.synthetic()
        path = self.source/'0.bin'
        os.link(path, self.home/'other')
        with self.assertRaises(ValueError):
            self.run_stage()
        path.unlink()
        path.mkdir()
        with self.assertRaises(ValueError):
            self.run_stage()
        self.assertEqual(list(self.stage.iterdir()), [])

    def test_redirected_directory(self):
        self.synthetic()
        outside = self.home/'unrelated'
        outside.mkdir()
        self.stage.rmdir()
        if os.name == 'nt':
            # A directory junction exercises the Windows reparse check without
            # requiring a symbolic-link privilege. Both ends are private scratch.
            import subprocess
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', 'stage', str(outside)],
                           cwd=self.home, check=True, stdout=subprocess.DEVNULL)
        else:
            self.stage.symlink_to(outside, target_is_directory=True)
        try:
            with self.assertRaises(ValueError):
                self.run_stage()
            self.assertEqual(list(outside.iterdir()), [])
        finally:
            if os.name == 'nt':
                self.stage.rmdir()
            else:
                self.stage.unlink()

    def test_linked_source_and_stage(self):
        self.synthetic()
        self.run_stage()
        final, = self.stage.iterdir()
        raw = final.read_bytes()
        for path in (final, self.source/'0.bin'):
            with self.subTest(name=path.name):
                other = self.home/'external'
                path.rename(other)
                if os.name == 'nt':
                    os.link(other, path)
                else:
                    path.symlink_to(other)
                for operation in (self.run_stage, lambda: prep.consume(self.home, 'ae-full')):
                    with self.assertRaises(ValueError):
                        operation()
                self.assertEqual(final.read_bytes(), raw)
                path.unlink()
                other.rename(path)
        self.assertEqual(prep.consume(self.home, 'ae-full'), raw)

    def test_interruptions(self):
        self.synthetic()
        existing = self.stage/'.ae-interrupted.tmp'
        existing.write_bytes(b'old temporary file')
        for obj, fn in ((os, 'fsync'), (prep, '_publish')):
            with patch.object(obj, fn, side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):
                    self.run_stage()
            self.assertEqual(list(self.stage.iterdir()), [existing])
            self.assertEqual(existing.read_bytes(), b'old temporary file')
        self.assertEqual(self.run_stage(), 'staged')

    def test_patch_during_write(self):
        self.synthetic()
        with patch.object(os, 'fsync', side_effect=lambda fd: self.blobs(4)):
            with self.assertRaises(ValueError):
                self.run_stage()
        self.assertEqual(list(self.stage.iterdir()), [])

    def test_destination_race(self):
        self.synthetic()
        original = prep._publish

        def raced(temp, final):
            final.write_bytes(b'concurrent output')
            original(temp, final)

        with patch.object(prep, '_publish', side_effect=raced):
            with self.assertRaises(FileExistsError):
                self.run_stage()
        final, = self.stage.iterdir()
        self.assertEqual(final.read_bytes(), b'concurrent output')

    def test_modified_stage(self):
        self.synthetic()
        self.run_stage()
        final, = self.stage.iterdir()
        data = final.read_bytes()
        for bad in (data[:-1], data+b'0', data[:-1]+bytes([data[-1]^1])):
            final.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.run_stage()
            with self.assertRaises(ValueError):
                prep.consume(self.home, 'ae-full')
            self.assertEqual(final.read_bytes(), bad)


if __name__ == '__main__':
    unittest.main()

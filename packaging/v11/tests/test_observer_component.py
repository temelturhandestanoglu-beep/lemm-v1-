#!/usr/bin/env python3
"""Optional observer packaging contracts; synthetic PE files are never executed."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

import fixtures

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('observer_finalizer', ROOT / 'packaging/v11/finalize.py')
finalizer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(finalizer)
NAME = 'LemmylevniPresentationObserver.exe'
REVISION = 'a' * 40


class ObserverComponent(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def image(self, machine=0x8664, dll=False):
        data = bytearray(fixtures.pe_bytes([], machine))
        if dll:
            flags = struct.unpack_from('<H', data, 0x80 + 22)[0]
            struct.pack_into('<H', data, 0x80 + 22, flags | 0x2000)
        path = self.root / NAME
        path.write_bytes(data)
        return path

    def catalog(self, with_observer):
        stage = self.root / 'stage'
        (stage / 'installer').mkdir(parents=True)
        (stage / 'installer/tr-TR.json').write_bytes((ROOT / 'packaging/h024/overlay/installer/tr-TR.json').read_bytes())
        dll = bytearray(fixtures.pe_bytes([], 0x8664))
        struct.pack_into('<H', dll, 0x80 + 22, 0x2022)
        for relative in ('OptiScaler.dll', 'x86/d3d9.dll', 'x86/dxgi.dll', 'x86/opengl32.dll'):
            path = stage / 'opennr' / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(dll)
        (stage / 'opennr/x86/OptiScalerDx9Host.exe').write_bytes(fixtures.pe_bytes([], 0x8664))
        rows = []
        if with_observer:
            path = stage / 'opennr' / NAME
            path.write_bytes(fixtures.pe_bytes([], 0x8664))
            rows.append((NAME, finalizer.sha(path), 'opennr/' + NAME))
        return finalizer.component_catalog(stage, rows, {'source_revision': REVISION})

    def test_absent_helper_is_optional_and_has_no_claimed_payload(self):
        catalog = self.catalog(False)
        observer = next(row for row in catalog['components'] if row['id'] == 'observer')
        self.assertTrue(observer['optional'])
        self.assertEqual(observer['files'], [])
        core = next(row for row in catalog['components'] if row['id'] == 'core')
        self.assertNotIn('observer', core['requires'])

    def test_present_helper_is_a_separate_x64_runtime_component(self):
        catalog = self.catalog(True)
        observer = next(row for row in catalog['components'] if row['id'] == 'observer')
        self.assertEqual(observer['requires'], {'core': 'L11Core1'})
        self.assertEqual(len(observer['files']), 1)
        record = observer['files'][0]
        self.assertEqual((record['scope'], record['path'], record['architecture']), ('runtime', NAME, 'x64'))
        core = next(row for row in catalog['components'] if row['id'] == 'core')
        self.assertFalse(any(row['path'] == NAME for row in core['files']))

    def test_omitted_observer_returns_explicit_absence(self):
        self.assertEqual(finalizer.observer_payload(None, None, None), {'included': False})

    def test_valid_parser_fixture_keeps_exact_file_identity(self):
        path = self.image()
        record = finalizer.observer_payload(path, finalizer.sha(path), REVISION)
        self.assertEqual(record, {'included': True, 'path': NAME, 'architecture': 'x64',
                                 'sha256': finalizer.sha(path), 'bytes': path.stat().st_size,
                                 'source_revision': REVISION})

    def test_partial_or_wrong_identity_is_rejected(self):
        path = self.image()
        for source, digest, revision in ((None, 'f' * 64, REVISION), (path, None, REVISION),
                                         (path, finalizer.sha(path), None), (path, 'f' * 64, REVISION),
                                         (path, finalizer.sha(path), 'short')):
            with self.subTest(source=source, digest=digest, revision=revision):
                with self.assertRaises(RuntimeError):
                    finalizer.observer_payload(source, digest, revision)

    def test_x86_and_dll_payloads_are_rejected(self):
        for machine, dll in ((0x14c, False), (0x8664, True)):
            path = self.image(machine, dll)
            with self.subTest(machine=machine, dll=dll):
                with self.assertRaises(RuntimeError):
                    finalizer.observer_payload(path, finalizer.sha(path), REVISION)

    def test_truncated_or_non_pe_payload_is_rejected(self):
        path = self.root / NAME
        for data in (b'', b'not a PE file', b'MZ' + b'\0' * 100,
                     fixtures.pe_bytes([], 0x8664)[:0xA0], fixtures.pe_bytes([], 0x8664)[:0x220]):
            path.write_bytes(data)
            with self.subTest(length=len(data)):
                with self.assertRaises(RuntimeError):
                    finalizer.observer_payload(path, finalizer.sha(path), REVISION)


if __name__ == '__main__':
    unittest.main()

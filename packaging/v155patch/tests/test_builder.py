"""Patch producer safety tests. Private PE images are never release artifacts."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]

def load():
    path = HERE / 'build.py'
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location('patch_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PatchBuilderTests(unittest.TestCase):
    def test_missing_or_nonpassing_build_evidence_is_rejected(self):
        builder = load()
        self.assertIsNotNone(builder, 'Incremental patch builder is absent')
        with tempfile.TemporaryDirectory() as td:
            binary = Path(td) / 'OptiScaler.dll'
            binary.write_bytes(b'not an executable')
            for report in ({}, {'passed': False}, {'passed': True, 'fixture': True}):
                with self.subTest(report=report), self.assertRaises(RuntimeError):
                    builder.checked_binary(binary, report, 'a' * 40)

    def test_cross_revision_or_hash_mismatch_cannot_enter_payload(self):
        builder = load()
        self.assertIsNotNone(builder)
        spec = importlib.util.spec_from_file_location('fixture_pe', HERE.parents[1] / 'packaging/v11/tests/fixtures.py')
        fixture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixture)
        with tempfile.TemporaryDirectory() as td:
            binary = Path(td) / 'OptiScaler.dll'
            data = bytearray(fixture.pe_bytes(['kernel32.dll'], 0x8664))
            data[0x96:0x98] = (0x2022).to_bytes(2, 'little')
            binary.write_bytes(data)
            revision = 'a' * 40
            report = dict(passed=True, source_revision=revision, sha256=builder.sha(binary), bytes=len(data))
            identity = builder.checked_binary(binary, report, revision)
            self.assertEqual(identity['architecture'], 'x64')
            for changed in (dict(report, source_revision='b' * 40), dict(report, sha256='0' * 64),
                            dict(report, bytes=1), dict(report, source_unchanged=False)):
                with self.subTest(report=changed), self.assertRaises(RuntimeError):
                    builder.checked_binary(binary, changed, revision)

    def test_vendor_notice_omission_or_tampering_blocks_distribution(self):
        builder = load()
        self.assertTrue(hasattr(builder, 'checked_notices'), 'SR redistribution notices are not enforced')
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            records = []
            for source in ('streamline-sdk/license.txt', 'streamline-sdk/3rd-party-licenses.md',
                           'streamline-sdk/bin/x64/nvngx_dlss.license.txt'):
                path = root / source
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('official notice fixture')
                records.append(dict(source=source, destination='Licenses/Streamline/'+path.name,
                                    artifact='streamline', sha256=builder.sha(path)))
            checked = builder.checked_notices(root, dict(licenses=records))
            self.assertEqual(len(checked), 3)
            (root / records[0]['source']).write_text('changed notice')
            with self.assertRaises(RuntimeError):
                builder.checked_notices(root, dict(licenses=records))
            with self.assertRaises(RuntimeError):
                builder.checked_notices(root, dict(licenses=records[1:]))

    def test_wrong_baseline_zip_is_rejected_without_output(self):
        builder = load()
        self.assertIsNotNone(builder, 'Incremental patch builder is absent')
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'base.zip'
            path.write_bytes(b'wrong release')
            with self.assertRaisesRegex(RuntimeError, 'baseline ZIP'):
                builder.verify_base(path)


if __name__ == '__main__':
    unittest.main()

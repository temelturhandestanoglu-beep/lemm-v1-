import hashlib
from pathlib import Path
import tempfile
from types import CodeType
import unittest

import integrated_fixtures as target
import recipe


class VerifiedHostFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = recipe.component('test_nr_submit')

    def test_only_expected_matrix_input_changes(self):
        path = self.engine.release.ROOT / 'packaging/v20/test_install.py'
        original = self.engine.installer.load('v238_fixture_matrix_test', path)
        adapted = target.matrix_fixture(original, b'parser test input')
        self.assertEqual(adapted.verified_host_input, b'parser test input')
        nested = [code for code in adapted.main.__code__.co_consts
                  if isinstance(code, CodeType) and code.co_name == 'add_later_user_files']
        self.assertEqual(len(nested), 1)
        self.assertIn('verified_host_input', nested[0].co_names)

    def test_managed_nr_must_match_original_and_index(self):
        fixture = self.engine.fixture
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp)
            protected = {}
            fixture.add_models(game, protected, 'DanielMFG/data', 'original')
            source = game / 'DanielMFG/data/nr-original.bin'
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            managed = game / 'OptiScaler/DanielMFG/lemmylevni-data'
            managed.mkdir(parents=True)
            (managed / 'nvngx_dlssnr.dll').write_bytes(source.read_bytes())
            index = managed / 'index.ini'
            record = f'[nr]\nFile=nvngx_dlssnr.dll\nSha256={digest}\n'
            index.write_text(record, encoding='utf-16')
            target.assert_protected(fixture, game, protected)
            index.write_text(record.replace(digest, '0' * 64), encoding='utf-16')
            with self.assertRaisesRegex(RuntimeError, 'indexed SHA'):
                target.assert_protected(fixture, game, protected)
            index.write_text(record, encoding='utf-16')
            (game / 'nvngx_dlssnr.dll').write_bytes(source.read_bytes())
            with self.assertRaisesRegex(RuntimeError, 'outside the managed'):
                target.assert_protected(fixture, game, protected)

    def test_corrupt_host_fixture_is_rejected_before_test_process(self):
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / 'neuralhub_host.dll'
            with copy.open('wb') as stream:
                stream.truncate(target.HOST_BYTES)
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                target.verified_host(copy)


if __name__ == '__main__':
    unittest.main()

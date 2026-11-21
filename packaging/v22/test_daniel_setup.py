"""The optional setup must be exact and must never become an installed runtime."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


MODULE = Path(__file__).with_name('daniel_setup.py')
PAYLOAD = b'controlled vendor setup archive\x00\xff'


class DanielSetupTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MODULE.is_file(), 'The full package has no verified Daniel setup companion')
        spec = importlib.util.spec_from_file_location('daniel_setup_under_test', MODULE)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / 'original.zip'
        self.source.write_bytes(PAYLOAD)
        self.tree = self.root / 'package'
        self.tree.mkdir()
        pins = patch.multiple(self.module, ARCHIVE_BYTES=len(PAYLOAD),
                              ARCHIVE_SHA256=hashlib.sha256(PAYLOAD).hexdigest())
        pins.start()
        self.addCleanup(pins.stop)

    def test_exact_companion_is_copied_without_touching_private_runtime(self):
        private = self.tree / 'DanielMFG/runtime/neuralhub_host.dll'
        private.parent.mkdir(parents=True)
        private.write_bytes(b'private host must stay unchanged')
        record = self.module.stage(self.source, self.tree)
        target = self.tree / 'Ekler/NeuralHub_v0.10.0-pre.1.zip'
        self.assertEqual(target.read_bytes(), PAYLOAD)
        self.assertEqual(self.source.read_bytes(), PAYLOAD)
        self.assertEqual(private.read_bytes(), b'private host must stay unchanged')
        self.assertIs(record['auto_install'], False)
        self.assertIs(record['runtime_installed'], False)
        self.assertIs(record['model_bundled'], False)
        self.module.verify(self.tree, record)

    def test_same_length_corruption_is_rejected_before_package_mutation(self):
        self.source.write_bytes(b'X' + PAYLOAD[1:])
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            self.module.stage(self.source, self.tree)
        self.assertEqual(list(self.tree.iterdir()), [])

    def test_missing_or_truncated_input_is_rejected_before_package_mutation(self):
        self.source.unlink()
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            self.module.stage(self.source, self.tree)
        self.source.write_bytes(PAYLOAD[:-1])
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            self.module.stage(self.source, self.tree)
        self.assertEqual(list(self.tree.iterdir()), [])

    def test_symlink_input_is_not_accepted_as_pinned_original(self):
        alias = self.root / 'alias.zip'
        alias.symlink_to(self.source)
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            self.module.stage(alias, self.tree)
        self.assertEqual(list(self.tree.iterdir()), [])

    def test_package_corruption_or_false_install_claim_is_rejected(self):
        record = self.module.stage(self.source, self.tree)
        with self.assertRaisesRegex(RuntimeError, 'metadata'):
            self.module.verify(self.tree, dict(record, runtime_installed=True))
        with self.assertRaisesRegex(RuntimeError, 'metadata'):
            self.module.verify(self.tree, dict(record, auto_install=0))
        target = self.tree / 'Ekler/NeuralHub_v0.10.0-pre.1.zip'
        target.write_bytes(b'X' + PAYLOAD[1:])
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            self.module.verify(self.tree, record)


if __name__ == '__main__':
    unittest.main(verbosity=2)

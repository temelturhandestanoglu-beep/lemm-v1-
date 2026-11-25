"""Exercise both vendor-source routes without loading a vendor DLL."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import tempfile
import unittest
from unittest.mock import patch

import recovered_assets


class RecoveredAssetTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / 'previous' / 'Ekler' / 'NeuralHub-NR'
        self.source.mkdir(parents=True)
        self.target = self.root / 'output'
        self.calls = []
        self.assets = {'model.dll': b'pinned model', 'LICENSE.txt': b'pinned original notice'}
        for name, data in self.assets.items():
            (self.source / name).write_bytes(data)

        def require(condition, message):
            if not condition:
                raise RuntimeError(message)

        def verify_previous(path):
            self.calls.append(('verify', path))
            require(path == self.source.parent.parent, 'Unexpected previous package')

        def matches(path, expected):
            return (path.is_file() and not path.is_symlink() and path.stat().st_size == expected['bytes']
                    and hashlib.sha256(path.read_bytes()).hexdigest() == expected['sha256'])

        self.companion = SimpleNamespace(
            ASSETS={name: dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                    for name, data in self.assets.items()}, EXTRAS='Ekler/NeuralHub-NR/',
            file_matches=matches, stage_assets=lambda source, target: self.calls.append(('original', source, target)))
        self.release = SimpleNamespace(companion=self.companion, verify_previous=verify_previous, require=require)
        recovered_assets.bind(self.release)

    def test_sealed_previous_assets_copy_byte_for_byte(self):
        self.companion.stage_assets(self.source, self.target)
        self.assertEqual(self.calls, [('verify', self.source.parent.parent)])
        for name, data in self.assets.items():
            self.assertEqual((self.target / self.companion.EXTRAS / name).read_bytes(), data)

    def test_original_archive_route_is_retained(self):
        source = self.root / 'official-archives'
        self.companion.stage_assets(source, self.target)
        self.assertEqual(self.calls, [('original', source, self.target)])

    def test_failed_previous_identity_prevents_copy(self):
        with patch.object(self.release, 'verify_previous', side_effect=RuntimeError('Previous package differs')):
            with self.assertRaisesRegex(RuntimeError, 'Previous package differs'):
                self.companion.stage_assets(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_bad_or_linked_asset_prevents_any_copy(self):
        item = self.source / 'LICENSE.txt'
        item.write_bytes(b'wrong same-size notice')
        with self.assertRaisesRegex(RuntimeError, 'asset identity'):
            self.companion.stage_assets(self.source, self.target)
        self.assertFalse(self.target.exists())
        item.unlink()
        external = self.root / 'license-copy'
        external.write_bytes(self.assets[item.name])
        item.symlink_to(external)
        with self.assertRaisesRegex(RuntimeError, 'asset identity'):
            self.companion.stage_assets(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_changed_copy_is_rejected(self):
        def changed(source, target):
            target.write_bytes(b'corrupted in transfer')
        with patch.object(recovered_assets.shutil, 'copyfile', changed):
            with self.assertRaisesRegex(RuntimeError, 'Copied NVIDIA asset identity'):
                self.companion.stage_assets(self.source, self.target)

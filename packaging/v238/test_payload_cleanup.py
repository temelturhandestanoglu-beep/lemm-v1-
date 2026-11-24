"""Regression checks for the exact INT4 tool-data alias shipped through 2.3.7."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import payload_cleanup as cleanup
import recipe


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = {'files': [], 'runtime': []}
        self.data = {'settings.txt': b'precision settings', 'vit/model.fix.bin': b'recovery table'}
        records = []
        for name, data in self.data.items():
            digest = hashlib.sha256(data).hexdigest()
            records.append((name, len(data), digest))
            for prefix in (cleanup.DUPLICATE, cleanup.CANONICAL):
                path = self.root / (prefix + name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                self.manifest['files'].append(dict(path=prefix + name, sha256=digest, bytes=len(data)))
            self.manifest['runtime'].append(dict(source=cleanup.CANONICAL + name,
                                                 destination='dlssnr-amd/int4/' + name, sha256=digest))
        self.pin = patch.object(cleanup, 'INVENTORY_SHA256', cleanup.inventory_digest(records))
        self.pin.start()
        self.addCleanup(self.pin.stop)

    def test_staging_removes_only_duplicate_bytes(self):
        parent_tool = self.root / 'compat-model-tools/dlssnr-int4-weights.exe'
        parent_tool.write_bytes(b'tool')
        manifest = copy.deepcopy(self.manifest)
        removed = cleanup.duplicate_rows(self.manifest)
        cleanup.remove_copies(self.root, removed)
        self.assertEqual(self.manifest, manifest)
        self.assertFalse((self.root / cleanup.DUPLICATE).exists())
        self.assertEqual(parent_tool.read_bytes(), b'tool')
        for name, data in self.data.items():
            self.assertEqual((self.root / (cleanup.CANONICAL + name)).read_bytes(), data)

    def test_rejects_lost_or_redirected_runtime_route_and_changed_pin(self):
        for mutate in (lambda m: m['runtime'].pop(),
                       lambda m: m['runtime'][0].update(source=cleanup.DUPLICATE + 'settings.txt'),
                       lambda m: m['runtime'][0].update(destination='another/file'),
                       lambda m: m['files'][1].update(sha256='0' * 64),
                       lambda m: m['files'][0].update(path=cleanup.DUPLICATE + '../protected.dll')):
            manifest = copy.deepcopy(self.manifest)
            mutate(manifest)
            with self.assertRaises(RuntimeError):
                cleanup.duplicate_rows(manifest)

    def test_composition_rejects_restored_alias_and_missing_or_altered_runtime(self):
        release = recipe.component('nr_submit')
        removed = cleanup.duplicate_rows(self.manifest)
        generated = {name: b'' for name in release.MUTABLE | {
            release.companion.BASE_METADATA, release.companion.PROVENANCE}}
        layer = release.Layer({}, {}, self.manifest, {}, generated)
        rows = [row.copy() for row in self.manifest['files'] if row['path'] not in removed]
        rows.extend({'path': name} for name in sorted(release.ADDED))
        final = dict(self.manifest, files=rows, nr_companion=release.companion.asset_record(), nr_submit={})
        release.verify_delta(final, layer)
        for mutate in (lambda m: m['files'].append(next(iter(removed.values()))),
                       lambda m: m['files'].pop(0), lambda m: m['files'][0].update(sha256='1' * 64),
                       lambda m: m['runtime'].pop()):
            invalid = copy.deepcopy(final)
            mutate(invalid)
            with self.assertRaises(RuntimeError):
                release.verify_delta(invalid, layer)

    def test_changed_canonical_content_cancels_removal_before_first_unlink(self):
        removed = cleanup.duplicate_rows(self.manifest)
        (self.root / (cleanup.CANONICAL + 'vit/model.fix.bin')).write_bytes(b'broken')
        with self.assertRaises(RuntimeError):
            cleanup.remove_copies(self.root, removed)
        self.assertTrue(all((self.root / name).is_file() for name in removed))

    def test_extra_or_linked_copy_cancels_removal(self):
        removed = cleanup.duplicate_rows(self.manifest)
        extra = self.root / (cleanup.DUPLICATE + 'extra.txt')
        extra.write_text('keep')
        with self.assertRaises(RuntimeError):
            cleanup.remove_copies(self.root, removed)
        extra.unlink()
        settings = self.root / (cleanup.DUPLICATE + 'settings.txt')
        settings.unlink()
        settings.symlink_to(self.root / (cleanup.CANONICAL + 'settings.txt'))
        with self.assertRaises(RuntimeError):
            cleanup.remove_copies(self.root, removed)
        self.assertTrue((self.root / (cleanup.DUPLICATE + 'vit/model.fix.bin')).is_file())

"""Regression tests for release migration identities and installer derivation."""
from pathlib import Path
import tempfile
import unittest

import recipe


class ReleaseTests(unittest.TestCase):
    def test_new_profile_keeps_old_inputs_pinned(self):
        current = recipe.component("nr_submit")
        previous = recipe.load("nr_submit")
        self.assertEqual(current.builder.VERSION, "2.3.7")
        self.assertEqual(current.PREFIX, "Lemmylevni-2.3.7-NR-Dahil")
        self.assertEqual(current.companion.BASE_SOURCE_MANIFEST, "evidence/2.3.7/source-manifest.json")
        self.assertEqual(current.PREVIOUS_SOURCE_MANIFEST, "evidence/2.3.6/source-manifest.json")
        self.assertEqual(current.PREVIOUS_IDENTITY["source_revision"], "95356098ea943304d35ffa440c8f32922788dfd9")
        self.assertEqual(current.builder.baseline.VERSION, "2.3.1")
        self.assertEqual(set(current.lifecycle_phases('x64', {'critical_sha256': 'new'})), {'fresh', 'upgrade'})
        self.assertEqual(previous.builder.VERSION, "2.3.6")
        self.assertEqual(previous.PREVIOUS_IDENTITY["source_revision"], "e5292495b9e941674ee9d2f799bceb2d9ad8f08e")

    def test_only_exact_fork_header_qualifies(self):
        release = recipe.component("build").release
        with tempfile.TemporaryDirectory() as scratch:
            header = Path(scratch) / "resource.h"
            header.write_text('#define VER_FORK_VERSION "2.3.6"\n#define VER_FORK_RELEASE_BUILD "final"\n')
            with self.assertRaisesRegex(RuntimeError, "2.3.7"):
                release.require_release_header(header)
            header.write_text(header.read_text().replace("2.3.6", "2.3.7"))
            self.assertEqual(release.require_release_header(header), "2.3.7")

    def test_installer_receipt_relabels_only_the_exact_field(self):
        release = recipe.component("nr_submit")
        original = b"# Previous 2.3.6 behavior\r\n@{product_version='2.3.6'}\r\n"
        expected = b"# Previous 2.3.6 behavior\r\n@{product_version='2.3.7'}\r\n"
        self.assertEqual(release.relabel_receipt(original, '2.3.6', '2.3.7'), expected)
        for invalid in (expected, original + original):
            with self.assertRaisesRegex(RuntimeError, "version missing or ambiguous"):
                release.relabel_receipt(invalid, '2.3.6', '2.3.7')

    def test_dx11_license_and_link_inputs_bind_to_source_snapshot(self):
        build = recipe.component('build')
        target, asset = next(iter(recipe.EXTRA_PAYLOAD.items()))
        files = {**recipe.STATIC_LIBRARY_SHA256, asset['source']: asset['sha256']}
        record = build.release_payload({'files': files})['release_payload']
        self.assertEqual(record['files'][target], asset)
        self.assertEqual(record['static_libraries'], recipe.STATIC_LIBRARY_SHA256)
        with self.assertRaisesRegex(RuntimeError, 'Pinned release payload differs'):
            build.release_payload({'files': recipe.STATIC_LIBRARY_SHA256})
        files[next(iter(recipe.STATIC_LIBRARY_SHA256))] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, 'Pinned static library differs'):
            build.release_payload({'files': files})

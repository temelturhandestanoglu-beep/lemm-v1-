"""Reject stale release headers and bind migration to the actual prior delivery."""
from pathlib import Path
import importlib.util
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
PROFILE = HERE / 'recipe.py'
# Before the new profile exists, run against its existing production predecessor.
if not PROFILE.is_file():
    PROFILE = HERE.parent / 'v2382/recipe.py'
sys.path.insert(0, str(PROFILE.parent))
spec = importlib.util.spec_from_file_location('v2383_release_under_test', PROFILE)
recipe = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = recipe
spec.loader.exec_module(recipe)


class ReleaseContractTests(unittest.TestCase):
    def test_current_header_is_accepted_and_old_deliveries_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'resource.h'
            path.write_text('#define VER_FORK_VERSION "2.3.8.3"\n#define VER_FORK_RELEASE_BUILD "final"\n')
            try:
                current = recipe.require_release_header(path)
            except RuntimeError as error:
                self.fail(f'Current delivery header was rejected: {error}')
            self.assertEqual(current, '2.3.8.3')
            for old in ('2.3.8.1', '2.3.8.2'):
                path.write_text(f'#define VER_FORK_VERSION "{old}"\n#define VER_FORK_RELEASE_BUILD "final"\n')
                with self.assertRaises(RuntimeError):
                    recipe.require_release_header(path)

    def test_historical_gate_does_not_accept_the_renumbered_source(self):
        current = HERE.parents[1] / 'OptiScaler/resource.h'
        if '#define VER_FORK_VERSION "2.3.8.3"' in current.read_text():
            self.assertEqual(recipe.require_release_header(current), '2.3.8.3')
        else:
            with self.assertRaisesRegex(RuntimeError, '2.3.8.3'):
                recipe.require_release_header(current)

    def test_upgrade_and_rollback_use_last_delivered_package(self):
        release = recipe.component('nr_submit')
        old_seal = '55fc979f522b2b3c852c4ddf39c19268f885ad581cdb0181e26e767884e26e2f'
        new_seal = 'a' * 64
        phases = [('install-previous', old_seal), ('update', new_seal),
                  ('rollback', old_seal), ('reapply', new_seal), ('uninstall', None)]
        self.assertEqual(release.lifecycle_phases('x86', {'critical_sha256': new_seal}), {'upgrade': phases})
        self.assertEqual(release.lifecycle_phases('x64', {'critical_sha256': new_seal})['upgrade'], phases)
        self.assertEqual(release.PREVIOUS_SOURCE_MANIFEST, 'evidence/2.3.8.2/source-manifest.json')
        self.assertEqual(release.PREVIOUS_INSTALLER_REVISION, '0971c53f3e23ab6bd5cbc286b2601902d38264e5')

    def test_receipts_relabel_exact_product_field_only(self):
        release = recipe.component('nr_submit')
        original = b"# Earlier 2.3.6 behavior\r\n@{product_version='2.3.6'}\r\n"
        expected = b"# Earlier 2.3.6 behavior\r\n@{product_version='2.3.8.3'}\r\n"
        self.assertEqual(release.relabel_receipt(original, '2.3.6', release.builder.VERSION), expected)
        for invalid in (expected, original + original):
            with self.assertRaises(RuntimeError):
                release.relabel_receipt(invalid, '2.3.6', release.builder.VERSION)


if __name__ == '__main__':
    unittest.main()

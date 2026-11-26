"""Reject stale release headers and bind migration to the actual prior delivery."""
from pathlib import Path
import importlib.util
import hashlib
import sys
import shutil
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
PROFILE = HERE / 'recipe.py'
sys.path.insert(0, str(PROFILE.parent))
spec = importlib.util.spec_from_file_location('v102_release_under_test', PROFILE)
recipe = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = recipe
spec.loader.exec_module(recipe)


class ReleaseContractTests(unittest.TestCase):
    def test_current_header_is_accepted_and_old_deliveries_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'resource.h'
            path.write_text('#define VER_FORK_VERSION "1.02"\n#define VER_FORK_RELEASE_BUILD "final"\n')
            try:
                current = recipe.require_release_header(path)
            except RuntimeError as error:
                self.fail(f'Current delivery header was rejected: {error}')
            self.assertEqual(current, '1.02')
            for old in ('1.0', '2.3.8.2', '2.3.8.3'):
                path.write_text(f'#define VER_FORK_VERSION "{old}"\n#define VER_FORK_RELEASE_BUILD "final"\n')
                with self.assertRaises(RuntimeError):
                    recipe.require_release_header(path)

    def test_actual_resource_keeps_upstream_file_and_new_product_versions_separate(self):
        root = HERE.parents[1]
        header = root / 'OptiScaler/resource.h'
        self.assertEqual(recipe.require_release_header(header), '1.02')
        compiler = shutil.which('c++')
        self.assertIsNotNone(compiler, 'A C++ compiler is required for the actual version macro contract')
        source = r'''#define OPTISCALER_BUILD_METADATA
#define _DEBUG
#include "resource.h"
#include <string_view>
constexpr unsigned file[] = {VER_FILE_VERSION};
constexpr unsigned product[] = {VER_PRODUCT_VERSION};
static_assert(file[0] == 10 && file[1] == 0 && file[2] == 0 && file[3] == 1);
static_assert(product[0] == 1 && product[1] == 2 && product[2] == 0 && product[3] == 0);
static_assert(std::string_view(OPTI_VERSION) == "10.0.0");
static_assert(std::string_view(VER_FORK_VERSION) == "1.02");
static_assert(std::string_view(VER_FORK_RELEASE_BUILD) == "final");
static_assert(std::string_view(VER_PRODUCT_VERSION_STR).substr(0, 10) == "1.02 final");
'''
        compiled = subprocess.run([compiler, '-std=c++17', '-fsyntax-only', '-x', 'c++',
                                   '-I', str(header.parent), '-'], input=source,
                                  text=True, capture_output=True, timeout=30)
        self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
        data = (root / 'OptiScaler/OptiScaler.rc').read_bytes()
        resource = data.decode('utf-16') if data.startswith((b'\xff\xfe', b'\xfe\xff')) else data.decode('utf-8')
        self.assertRegex(resource, r'\bFILEVERSION\s+VER_FILE_VERSION\b')
        self.assertRegex(resource, r'\bPRODUCTVERSION\s+VER_PRODUCT_VERSION\b')
        self.assertRegex(resource, r'"ProductVersion",\s+VER_PRODUCT_VERSION_STR\b')

    def test_upgrade_and_rollback_use_last_delivered_package(self):
        release = recipe.component('nr_submit')
        old_seal = 'f72fb0e24183295373b28f71410642a940056984c2831cde11e72dd74038ba0e'
        new_seal = 'a' * 64
        phases = [('install-previous', old_seal), ('update', new_seal),
                  ('rollback', old_seal), ('reapply', new_seal), ('uninstall', None)]
        self.assertEqual(release.lifecycle_phases('x86', {'critical_sha256': new_seal}), {'upgrade': phases})
        self.assertEqual(release.lifecycle_phases('x64', {'critical_sha256': new_seal})['upgrade'], phases)
        self.assertEqual(release.PREVIOUS_SOURCE_MANIFEST, 'evidence/1.0/source-manifest.json')
        self.assertEqual(release.PREVIOUS_INSTALLER_REVISION, 'caadef6a691b1e7758b3612127760f76db24d363')

    def test_capture_tools_are_bound_to_source_and_packaged_beside_instructions(self):
        builder = recipe.component('build')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'source'
            stage = Path(temporary) / 'package'
            snapshot = {'files': {}}
            for relative in set(builder.release_files().values()):
                source = root / relative
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_text(relative)
                snapshot['files'][relative] = hashlib.sha256(source.read_bytes()).hexdigest()
            builder.stage_release_docs(stage, snapshot, repo=root)
            for target, relative in (
                ('capture-stability102.ps1', 'tools/capture-stability102.ps1'),
                ('analyze-stability102.py', 'tools/analyze-stability102.py'),
                ('OKU.md', 'docs/releases/1.02/TANILAMA.md'),
            ):
                self.assertEqual((stage / 'tanilama' / target).read_text(), relative)
            self.assertEqual((stage / 'RAPOR-KAPSAMI.md').read_text(), 'docs/releases/1.02/RAPOR-KAPSAMI.md')
            (root / 'tools/capture-stability102.ps1').write_text('edited after the build')
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                builder.stage_release_docs(stage, snapshot, repo=root)

    def test_saved_f5_is_present_before_the_upgrade_and_checked_at_rollback(self):
        fixture = recipe.settings_fixture()
        values = fixture.expected_profile({'DlssNr': {'Enabled': 'true'}}, Path('/test/Game'), '')
        self.assertEqual(values['DlssNr'], {'Enabled': 'true', 'DanielNrPasses': '3', 'LegacyFlowEngine': '1'})
        self.assertNotIn('LegacyFlowEngine', fixture.FAST)
        release = recipe.component('nr_submit')
        rows = fixture.phases(release, {'source_revision': 'a' * 40})
        self.assertEqual([(phase, version, profile) for phase, _, version, profile in rows],
                         [('install-previous', '1.0', 'legacy.ini'), ('upgrade', '1.02', 'legacy.ini'),
                          ('retry', '1.02', 'saved.ini'), ('rollback', '1.0', 'saved.ini')])

    def test_receipts_relabel_exact_product_field_only(self):
        release = recipe.component('nr_submit')
        original = b"# Earlier 2.3.6 behavior\r\n@{product_version='2.3.6'}\r\n"
        expected = b"# Earlier 2.3.6 behavior\r\n@{product_version='1.02'}\r\n"
        self.assertEqual(release.relabel_receipt(original, '2.3.6', release.builder.VERSION), expected)
        for invalid in (expected, original + original):
            with self.assertRaises(RuntimeError):
                release.relabel_receipt(invalid, '2.3.6', release.builder.VERSION)


if __name__ == '__main__':
    unittest.main()

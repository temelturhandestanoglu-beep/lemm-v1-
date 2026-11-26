"""Reject stale release headers and bind migration to the actual prior delivery."""
from pathlib import Path
import importlib.util
import sys
import shutil
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
PROFILE = HERE / 'recipe.py'
sys.path.insert(0, str(PROFILE.parent))
spec = importlib.util.spec_from_file_location('v100_release_under_test', PROFILE)
recipe = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = recipe
spec.loader.exec_module(recipe)


class ReleaseContractTests(unittest.TestCase):
    def test_current_header_is_accepted_and_old_deliveries_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'resource.h'
            path.write_text('#define VER_FORK_VERSION "1.0"\n#define VER_FORK_RELEASE_BUILD "final"\n')
            try:
                current = recipe.require_release_header(path)
            except RuntimeError as error:
                self.fail(f'Current delivery header was rejected: {error}')
            self.assertEqual(current, '1.0')
            for old in ('2.3.8.1', '2.3.8.2', '2.3.8.3'):
                path.write_text(f'#define VER_FORK_VERSION "{old}"\n#define VER_FORK_RELEASE_BUILD "final"\n')
                with self.assertRaises(RuntimeError):
                    recipe.require_release_header(path)

    def test_actual_resource_keeps_upstream_file_and_new_product_versions_separate(self):
        root = HERE.parents[1]
        header = root / 'OptiScaler/resource.h'
        if '#define VER_FORK_VERSION "1.0"' not in header.read_text():
            with self.assertRaisesRegex(RuntimeError, '1.0'):
                recipe.require_release_header(header)
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            header = Path(temporary.name) / 'resource.h'
            header.write_bytes(subprocess.check_output(['git', '-C', str(root), 'show',
                'caadef6a691b1e7758b3612127760f76db24d363:OptiScaler/resource.h']))
        self.assertEqual(recipe.require_release_header(header), '1.0')
        compiler = shutil.which('c++')
        self.assertIsNotNone(compiler, 'A C++ compiler is required for the actual version macro contract')
        source = r'''#define OPTISCALER_BUILD_METADATA
#define _DEBUG
#include "resource.h"
#include <string_view>
constexpr unsigned file[] = {VER_FILE_VERSION};
constexpr unsigned product[] = {VER_PRODUCT_VERSION};
static_assert(file[0] == 10 && file[1] == 0 && file[2] == 0 && file[3] == 1);
static_assert(product[0] == 1 && product[1] == 0 && product[2] == 0 && product[3] == 0);
static_assert(std::string_view(OPTI_VERSION) == "10.0.0");
static_assert(std::string_view(VER_FORK_VERSION) == "1.0");
static_assert(std::string_view(VER_FORK_RELEASE_BUILD) == "final");
static_assert(std::string_view(VER_PRODUCT_VERSION_STR).substr(0, 7) == "1.0 fin");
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
        expected = b"# Earlier 2.3.6 behavior\r\n@{product_version='1.0'}\r\n"
        self.assertEqual(release.relabel_receipt(original, '2.3.6', release.builder.VERSION), expected)
        for invalid in (expected, original + original):
            with self.assertRaises(RuntimeError):
                release.relabel_receipt(invalid, '2.3.6', release.builder.VERSION)


if __name__ == '__main__':
    unittest.main()

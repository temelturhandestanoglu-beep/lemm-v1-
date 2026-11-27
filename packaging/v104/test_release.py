"""Reject stale release headers and bind migration to the actual prior delivery."""
from pathlib import Path
import ast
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
spec = importlib.util.spec_from_file_location('v104_release_under_test', PROFILE)
recipe = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = recipe
spec.loader.exec_module(recipe)


class ReleaseContractTests(unittest.TestCase):
    def test_current_header_is_accepted_and_old_deliveries_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'resource.h'
            path.write_text('#define VER_FORK_VERSION "1.04"\n#define VER_FORK_RELEASE_BUILD "rc2"\n')
            try:
                current = recipe.require_release_header(path)
            except RuntimeError as error:
                self.fail(f'Current delivery header was rejected: {error}')
            self.assertEqual(current, '1.04')
            for old in ('1.03', '2.3.8.2', '2.3.8.3'):
                path.write_text(f'#define VER_FORK_VERSION "{old}"\n#define VER_FORK_RELEASE_BUILD "rc2"\n')
                with self.assertRaises(RuntimeError):
                    recipe.require_release_header(path)

    def test_previous_rc1_header_is_rejected_at_the_same_product_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'resource.h'
            path.write_text('#define VER_FORK_VERSION "1.04"\n#define VER_FORK_RELEASE_BUILD "rc1"\n')
            with self.assertRaises(RuntimeError):
                recipe.require_release_header(path)

    def test_actual_resource_keeps_upstream_file_and_new_product_versions_separate(self):
        root = HERE.parents[1]
        header = root / 'OptiScaler/resource.h'
        self.assertEqual(recipe.require_release_header(header), '1.04')
        compiler = shutil.which('c++')
        self.assertIsNotNone(compiler, 'A C++ compiler is required for the actual version macro contract')
        source = r'''#define OPTISCALER_BUILD_METADATA
#define _DEBUG
#include "resource.h"
#include <string_view>
constexpr unsigned file[] = {VER_FILE_VERSION};
constexpr unsigned product[] = {VER_PRODUCT_VERSION};
static_assert(file[0] == 10 && file[1] == 0 && file[2] == 0 && file[3] == 1);
static_assert(product[0] == 1 && product[1] == 4 && product[2] == 0 && product[3] == 0);
static_assert(std::string_view(OPTI_VERSION) == "10.0.0");
static_assert(std::string_view(VER_FORK_VERSION) == "1.04");
static_assert(std::string_view(VER_FORK_RELEASE_BUILD) == "rc2");
static_assert(std::string_view(VER_PRODUCT_VERSION_STR).substr(0, 8) == "1.04 rc2");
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

    def test_same_version_upgrade_and_rollback_use_last_delivered_seal(self):
        release = recipe.component('nr_submit')
        old_seal = '71c2e2583c33ac1c2f837122b9d262efea26f9e4eb429381178cc3f2d2743ed2'
        new_seal = 'a' * 64
        phases = [('install-previous', old_seal), ('update', new_seal),
                  ('rollback', old_seal), ('reapply', new_seal), ('uninstall', None)]
        self.assertEqual(release.lifecycle_phases('x86', {'critical_sha256': new_seal}), {'same-version': phases})
        x64 = release.lifecycle_phases('x64', {'critical_sha256': new_seal})
        self.assertEqual(set(x64), {'fresh', 'same-version'})
        self.assertEqual(x64['same-version'], phases)
        self.assertEqual(release.PREVIOUS_SOURCE_MANIFEST, 'evidence/1.04/source-manifest.json')
        self.assertEqual(release.PREVIOUS_INSTALLER_REVISION, 'fab212075782a749a39608a410ffc29a0f935253')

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
                ('capture-stability103.ps1', 'tools/capture-stability103.ps1'),
                ('analyze-stability103.py', 'tools/analyze-stability103.py'),
                ('OKU.md', 'docs/releases/1.04/TANILAMA.md'),
            ):
                self.assertEqual((stage / 'tanilama' / target).read_text(), relative)
            self.assertEqual((stage / 'RAPOR-KAPSAMI.md').read_text(), 'docs/releases/1.04/RAPOR-KAPSAMI.md')
            (root / 'tools/capture-stability103.ps1').write_text('edited after the build')
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                builder.stage_release_docs(stage, snapshot, repo=root)

    def test_saved_f5_is_present_before_the_upgrade_and_checked_at_rollback(self):
        fixture = recipe.settings_fixture()
        values = fixture.expected_profile({'DlssNr': {'Enabled': 'true'}}, Path('/test/Game'), '')
        self.assertEqual(values['DlssNr'], {'Enabled': 'true', 'DanielNrPasses': '3', 'LegacyFlowEngine': '1'})
        self.assertNotIn('LegacyFlowEngine', fixture.FAST)
        release = recipe.component('nr_submit')
        rows = fixture.phases(release, {'source_revision': 'a' * 40, 'critical_sha256': 'a' * 64})
        old_revision = 'fab212075782a749a39608a410ffc29a0f935253'
        old_seal = '71c2e2583c33ac1c2f837122b9d262efea26f9e4eb429381178cc3f2d2743ed2'
        self.assertEqual([(phase, identity['source_revision'], identity['critical_sha256'], version, profile)
                          for phase, identity, version, profile in rows],
                         [('install-previous', old_revision, old_seal, '1.04', 'legacy.ini'),
                          ('upgrade', 'a' * 40, 'a' * 64, '1.04', 'legacy.ini'),
                          ('retry', 'a' * 40, 'a' * 64, '1.04', 'saved.ini'),
                          ('rollback', old_revision, old_seal, '1.04', 'saved.ini')])

    def test_receipts_relabel_exact_product_field_only(self):
        release = recipe.component('nr_submit')
        original = b"# Earlier 2.3.6 behavior\r\n@{product_version='2.3.6'}\r\n"
        expected = b"# Earlier 2.3.6 behavior\r\n@{product_version='1.04'}\r\n"
        self.assertEqual(release.relabel_receipt(original, '2.3.6', release.builder.VERSION), expected)
        for invalid in (expected, original + original):
            with self.assertRaises(RuntimeError):
                release.relabel_receipt(invalid, '2.3.6', release.builder.VERSION)


class SettingsRetryCoreIdentityTests(unittest.TestCase):
    def setUp(self):
        self.release = recipe.component('nr_submit')
        fixture = recipe.settings_fixture()
        self.assertEqual(self.release.PREVIOUS_PRODUCT_VERSION, '1.04')
        self.assertEqual(self.release.builder.VERSION, '1.04')
        self.identity = dict(self.release.PREVIOUS_IDENTITY,
                             source_revision='a' * 40, critical_sha256='a' * 64)
        self.phases = fixture.phases(self.release, self.identity)

        # Execute the actual run() selector and its immediately following guard.
        # Only the installer/process boundary is omitted; require() and sha() are real.
        source = Path(fixture.__file__)
        tree = ast.parse(source.read_text(), filename=str(source))
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        loop = next(node for node in ast.walk(run)
                    if isinstance(node, ast.For) and isinstance(node.iter, ast.Call)
                    and isinstance(node.iter.func, ast.Name) and node.iter.func.id == 'phases')
        selectors = [index for index, node in enumerate(loop.body)
                     if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == 'expected_core'
                             for target in node.targets)]
        self.assertEqual(len(selectors), 1, 'run() must have one installed core selector')
        index = selectors[0]
        guard = loop.body[index + 1]
        self.assertIsInstance(guard, ast.Expr)
        self.assertIsInstance(guard.value, ast.Call)
        self.assertIsInstance(guard.value.func, ast.Attribute)
        self.assertEqual(ast.unparse(guard.value.func), 'release.require')
        self.boundary = compile(ast.Module(body=[loop.body[index], guard], type_ignores=[]),
                                str(source), 'exec')

        temporary = tempfile.TemporaryDirectory(prefix='settings-core-identity-')
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.previous_core = root / 'previous/opennr/OptiScaler.dll'
        self.current_core = root / 'current/opennr/OptiScaler.dll'
        self.core = root / 'Game with spaces/version.dll'
        for path in (self.previous_core, self.current_core, self.core):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.previous_core.write_bytes(b'previous 1.04 rc1 core\x00\x01')
        self.current_core.write_bytes(b'current 1.04 rc2 core\x00\x02')
        self.assertNotEqual(self.release.sha(self.previous_core), self.release.sha(self.current_core))
        self.expected = {'install-previous': self.previous_core, 'upgrade': self.current_core,
                         'retry': self.current_core, 'rollback': self.previous_core}
        self.assertEqual([row[0] for row in self.phases], list(self.expected))

    def boundary_inputs(self, row):
        phase, package_identity, version, _ = row
        return dict(release=self.release, previous_core=self.previous_core, current_core=self.current_core,
                    core=self.core, phase=phase, package_identity=dict(package_identity), version=version,
                    state={'status': 'installed', 'packageHash': package_identity['critical_sha256']},
                    assets={'package_sha256': package_identity['critical_sha256'],
                            'source_revision': package_identity['source_revision'], 'product_version': version})

    def test_actual_phase_guard_accepts_the_correct_core_at_the_same_product_version(self):
        for row in self.phases:
            phase = row[0]
            with self.subTest(phase=phase):
                shutil.copyfile(self.expected[phase], self.core)
                values = self.boundary_inputs(row)
                exec(self.boundary, values)
                self.assertEqual(values['expected_core'], self.expected[phase])

    def test_actual_phase_guard_rejects_the_other_release_core_and_corrupt_bytes(self):
        for row in self.phases:
            phase = row[0]
            wrong = self.current_core if self.expected[phase] == self.previous_core else self.previous_core
            for payload, content in (('other-release', wrong.read_bytes()), ('corrupt', b'invalid core')):
                with self.subTest(phase=phase, payload=payload):
                    self.core.write_bytes(content)
                    with self.assertRaisesRegex(RuntimeError, 'Wrong installed source, version or seal'):
                        exec(self.boundary, self.boundary_inputs(row))

    def test_actual_phase_guard_preserves_identity_source_version_and_status_checks(self):
        mutations = (
            ('status', {'state': {'status': 'removed'}}),
            ('state-seal', {'state': {'packageHash': 'b' * 64}}),
            ('assets-seal', {'assets': {'package_sha256': 'b' * 64}}),
            ('matching-wrong-seals', {'state': {'packageHash': 'b' * 64},
                                      'assets': {'package_sha256': 'b' * 64}}),
            ('source', {'assets': {'source_revision': 'b' * 40}}),
            ('version', {'assets': {'product_version': '1.03'}}),
            ('expected-seal', {'package_identity': {'critical_sha256': 'b' * 64}}),
            ('expected-source', {'package_identity': {'source_revision': 'b' * 40}}),
        )
        for row in self.phases:
            phase = row[0]
            shutil.copyfile(self.expected[phase], self.core)
            for label, changes in mutations:
                with self.subTest(phase=phase, mismatch=label):
                    values = self.boundary_inputs(row)
                    for key, fields in changes.items():
                        values[key].update(fields)
                    with self.assertRaisesRegex(RuntimeError, 'Wrong installed source, version or seal'):
                        exec(self.boundary, values)


if __name__ == '__main__':
    unittest.main()

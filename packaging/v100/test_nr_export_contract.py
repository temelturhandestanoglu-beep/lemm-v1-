"""Exercise the release-only NR ABI transition with parser-only PE fixtures."""

import copy
import importlib.util
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import recipe


ROOT = Path(__file__).resolve().parents[2]
REVISION = 'a' * 40
OLD_DIGEST = 'ddf0fa03926d8bb339b0a1313deba31d38aa7a1a22ea4bac8ea93ce44b751269'
NEW_DIGEST = '0ee28ec2cc98dfb92213fd81d5325d6af199d7920968b674c377975a216bffc2'
OLD_EXPORTS = tuple(enumerate((
    'LmxxfNrGetApi', 'MochizukiNrGetControlDefaults', 'MochizukiNrGetFeatures',
    'MochizukiNrGetInfo', 'MochizukiNrPipelineCheckW', 'MochizukiNrSetControls',
    'MochizukiNrSetExposure', 'MochizukiNrReleaseIdle',
), 1))
NEW_EXPORTS = OLD_EXPORTS + ((9, 'MochizukiNrPrepareModel'),)
INVALID_EXPORTS = {
    'old': OLD_EXPORTS,
    'missing-existing': tuple(row for row in NEW_EXPORTS if row[0] != 4),
    'unknown-name': OLD_EXPORTS + ((9, 'UnknownPrepareModel'),),
    'extra': NEW_EXPORTS + ((10, 'UnexpectedExport'),),
    'changed-ordinal': OLD_EXPORTS + ((10, 'MochizukiNrPrepareModel'),),
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


PE = load('nr_export_pe_fixture', ROOT / 'packaging/v11/tests/fixtures.py')


def pe_bytes(exports=NEW_EXPORTS, machine=0x8664, *, dll=True):
    """Real name/ordinal tables for the PE parser; never executed or packaged."""
    data = bytearray(PE.pe_bytes([], machine))
    flags = struct.unpack_from('<H', data, 0x96)[0]
    struct.pack_into('<H', data, 0x96, flags | 0x2000 if dll else flags & ~0x2000)
    struct.pack_into('<II', data, 0x98 + (112 if machine == 0x8664 else 96), 0x1100, 0x500)
    count = max((ordinal for ordinal, name in exports), default=0)
    struct.pack_into('<IIHH7I', data, 0x300, 0, 0, 0, 0, 0, 1, count, len(exports),
                     0x1140, 0x1180, 0x11c0)
    position = 0x400
    for index, (ordinal, name) in enumerate(sorted(exports, key=lambda row: row[1])):
        struct.pack_into('<I', data, 0x340 + 4 * (ordinal - 1), 0x1000)
        struct.pack_into('<I', data, 0x380 + 4 * index, position + 0xe00)
        struct.pack_into('<H', data, 0x3c0 + 2 * index, ordinal - 1)
        encoded = name.encode('ascii') + b'\0'
        data[position:position + len(encoded)] = encoded
        position += len(encoded)
    return bytes(data)


class NrExportContractTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.builder = recipe.component('build')
        self.snapshot = dict(schema=1, revision=REVISION, files={'source.cpp': 'b' * 64})

    def candidate(self, exports=NEW_EXPORTS, machine=0x8664):
        binary = self.work / 'MochizukiNrRuntime.dll'
        binary.write_bytes(pe_bytes(exports, machine))
        identity = self.builder.common.file_identity(binary)
        digest = self.builder.identity.snapshot_digest(self.snapshot)
        report = dict(passed=True, source_revision=REVISION, source_commit=REVISION,
                      source_matches_revision=True, source_unchanged=True, full_clean_build=True,
                      source_manifest_sha256=digest, source_manifest_sha256_after=digest,
                      source_file_count=1, compiled_translation_units=6, native_runtime_dll_only=True,
                      sha256=identity['sha256'], bytes=identity['bytes'])
        return binary, report, identity

    def validators(self):
        # Exercise the actual globals read by both entry points, not a separate helper.
        return {
            'collect_builds': self.builder.legacy.collect_builds.__globals__['validate_binary'],
            'verify_package': self.builder.verify_package.__globals__['validate_binary'],
        }

    def validate(self, validator, binary, report, baseline=OLD_DIGEST):
        return validator(binary, report, REVISION, 'nr-runtime', self.snapshot,
                         baseline_exports=baseline)

    def test_current_nr_abi_passes_both_entry_point_gates(self):
        binary, report, identity = self.candidate()
        self.assertEqual(identity['exports_sha256'], NEW_DIGEST)
        for path, validator in self.validators().items():
            with self.subTest(path=path):
                try:
                    accepted = self.validate(validator, binary, report)
                except RuntimeError as error:
                    self.fail(str(error))
                self.assertEqual(accepted, identity)

    def test_linker_definition_produces_the_pinned_name_and_ordinal_table(self):
        definition = ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.def'
        exports = []
        for line in definition.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith(('LIBRARY ', 'EXPORTS', ';')):
                continue
            parsed = re.fullmatch(r'(\w+)\s+@(\d+)', line)
            self.assertIsNotNone(parsed, line)
            exports.append((int(parsed[2]), parsed[1]))
        binary, report, identity = self.candidate(tuple(exports))
        for validator in self.validators().values():
            self.assertEqual(self.validate(validator, binary, report), identity)

    def test_new_process_reconstructs_the_abi_binding(self):
        # Matrix children start a fresh interpreter; parent-only monkeypatches
        # cannot make this actual collection/verification check pass.
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent),
                           PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run(
            [sys.executable, '-B', '-m', 'unittest',
             'test_nr_export_contract.NrExportContractTests.test_current_nr_abi_passes_both_entry_point_gates'],
            cwd=ROOT, env=environment, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_last_delivered_candidate_and_new_era_profiles_share_one_process(self):
        for directory, version in (('v2382', '2.3.8.2'), ('v2383', '2.3.8.3')):
            previous_path = ROOT / 'packaging' / directory / 'recipe.py'
            with self.subTest(previous=version), patch.dict(sys.modules), \
                 patch.object(sys, 'path', [str(previous_path.parent), *sys.path]):
                sys.modules.pop('nr_export_contract', None)
                prior_recipe = load('nr_historical_' + directory, previous_path)
                prior = prior_recipe.component('build')
                try:
                    current = recipe.component('build')
                except RuntimeError as error:
                    self.fail(f'1.0 could not load after the {version} ABI profile: {error}')
                self.assertEqual((prior.VERSION, current.VERSION), (version, '1.0'))
                binary, report, identity = self.candidate()
                for profile in (current, prior):
                    for validator in (profile.validate_binary, profile.legacy.validate_binary):
                        self.assertEqual(self.validate(validator, binary, report), identity)
                binary, report, _ = self.candidate(OLD_EXPORTS)
                for profile in (current, prior):
                    with self.assertRaisesRegex(RuntimeError, 'export'):
                        self.validate(profile.validate_binary, binary, report)

    def test_old_missing_unknown_extra_or_moved_exports_fail_both_gates(self):
        for label, exports in INVALID_EXPORTS.items():
            binary, report, _ = self.candidate(exports)
            for path, validator in self.validators().items():
                with self.subTest(case=label, path=path):
                    with self.assertRaisesRegex(RuntimeError, 'export'):
                        self.validate(validator, binary, report)

    def test_only_the_pinned_old_baseline_can_authorize_transition(self):
        binary, report, _ = self.candidate()
        for baseline in (None, '', NEW_DIGEST, 'f' * 64):
            for path, validator in self.validators().items():
                with self.subTest(baseline=baseline, path=path):
                    with self.assertRaisesRegex(RuntimeError, 'export'):
                        self.validate(validator, binary, report, baseline)

    def test_nr_transition_preserves_build_identity_and_source_guards(self):
        binary, report, _ = self.candidate()
        changes = {
            'passed': False, 'fixture': True, 'fixture_payload': True, 'fixture_build': True,
            'source_revision': 'c' * 40, 'sha256': '0' * 64, 'bytes': 0,
            'source_matches_revision': False, 'source_unchanged': False, 'full_clean_build': False,
            'source_manifest_sha256': 'd' * 64, 'source_manifest_sha256_after': 'e' * 64,
            'source_file_count': 2, 'source_commit': 'f' * 40,
            'compiled_translation_units': 5, 'native_runtime_dll_only': False,
        }
        for field, value in changes.items():
            for path, validator in self.validators().items():
                with self.subTest(field=field, path=path):
                    with self.assertRaisesRegex(RuntimeError, 'identity|source|clean|six-unit'):
                        self.validate(validator, binary, {**report, field: value})
        binary, report, _ = self.candidate(machine=0x14c)
        for validator in self.validators().values():
            with self.assertRaisesRegex(RuntimeError, 'architecture'):
                self.validate(validator, binary, report)

    def test_other_roles_keep_the_original_export_contract(self):
        sources = {'host.cpp': 'a' * 64}
        for path, validator in self.validators().items():
            binary, report, identity = self.candidate(OLD_EXPORTS)
            report.update(source_sha256=sources, source_sha256_after=sources)
            with self.subTest(path=path):
                self.assertEqual(validator(binary, report, REVISION, 'host', sources,
                                           baseline_exports=OLD_DIGEST), identity)
                binary, report, _ = self.candidate()
                report.update(source_sha256=sources, source_sha256_after=sources)
                with self.assertRaisesRegex(RuntimeError, 'export'):
                    validator(binary, report, REVISION, 'host', sources, baseline_exports=OLD_DIGEST)

    def test_historical_recipe_instances_do_not_inherit_the_transition(self):
        historical = {
            'v2381': load('nr_historical_v2381', ROOT / 'packaging/v2381/recipe.py').component('build'),
            'v238': load('nr_historical_v238', ROOT / 'packaging/v238/recipe.py').component('build'),
            'v236': recipe.load('build'),
            'v231': load('nr_historical_v231', ROOT / 'packaging/v231/build.py'),
            'v164': load('nr_historical_v164', ROOT / 'packaging/v164/build.py'),
        }
        for version, module in historical.items():
            with self.subTest(version=version):
                binary, report, identity = self.candidate(OLD_EXPORTS)
                self.assertEqual(identity['exports_sha256'], OLD_DIGEST)
                self.assertEqual(self.validate(module.validate_binary, binary, report), identity)
                binary, report, _ = self.candidate()
                with self.assertRaisesRegex(RuntimeError, 'export'):
                    self.validate(module.validate_binary, binary, report)

    def staging_fixture(self, exports=NEW_EXPORTS):
        tree = self.work / 'tree'
        catalog = dict(source_revision='b' * 40, components=[dict(id='core', version='2.3.1', files=[])])
        info = dict(x86_transport=[])
        replacements = {}
        for role, relative in self.builder.ROUTES.items():
            base = tree / relative
            base.parent.mkdir(parents=True, exist_ok=True)
            base.write_bytes(pe_bytes(OLD_EXPORTS if role == 'nr-runtime' else (),
                                      0x14c if role in self.builder.legacy.PROXIES else 0x8664,
                                      dll=role != 'host'))
            identity = self.builder.common.file_identity(base)
            catalog['components'][0]['files'].append(dict(source=relative, path=base.name, **identity))
            if role not in ('core', 'nr-runtime'):
                info['x86_transport'].append(dict(path=relative, **identity))
            candidate = self.work / 'candidates' / base.name
            candidate.parent.mkdir(exist_ok=True)
            candidate.write_bytes(pe_bytes(exports) if role == 'nr-runtime' else base.read_bytes() + b'new')
            rebuilt = self.builder.common.file_identity(candidate)
            replacements[role] = (candidate, dict(passed=True, source_revision=REVISION,
                                                  sha256=rebuilt['sha256'], bytes=rebuilt['bytes']), rebuilt)
        layout = tree / 'installer/h024/layout.ps1'
        layout.parent.mkdir(parents=True)
        rows = catalog['components'][0]['files']
        pins = {kind: next(row['sha256'] for row in rows if row['source'] == self.builder.ROUTES[kind])
                for kind in self.builder.legacy.PROXIES}
        layout.write_text('$pins=@{' + ';'.join("'" + kind + ".dll'='" + digest + "'"
                                               for kind, digest in pins.items()) + '}\n')
        return tree, catalog, info, replacements

    def test_staging_copies_exact_new_abi_and_updates_current_catalog(self):
        tree, catalog, info, replacements = self.staging_fixture()
        try:
            self.builder.legacy.replace_binaries(tree, catalog, info, replacements, REVISION)
        except RuntimeError as error:
            self.fail(str(error))
        self.assertEqual(catalog['source_revision'], REVISION)
        for role, (candidate, report, identity) in replacements.items():
            with self.subTest(role=role):
                relative = self.builder.ROUTES[role]
                self.assertEqual((tree / relative).read_bytes(), candidate.read_bytes())
                row = next(row for row in catalog['components'][0]['files'] if row['source'] == relative)
                self.assertEqual({key: row[key] for key in identity}, identity)
        self.assertEqual(info['mochi_runtime_source_revision'], REVISION)
        self.assertTrue(info['mochi_runtime_rebuilt'])

    def assert_staging_rejected_without_mutation(self, fixture):
        tree, catalog, info, replacements = fixture
        before_files = {path.relative_to(tree): path.read_bytes() for path in tree.rglob('*') if path.is_file()}
        before_catalog, before_info = copy.deepcopy(catalog), copy.deepcopy(info)
        with self.assertRaises(RuntimeError):
            self.builder.legacy.replace_binaries(tree, catalog, info, replacements, REVISION)
        self.assertEqual({path.relative_to(tree): path.read_bytes() for path in tree.rglob('*') if path.is_file()},
                         before_files)
        self.assertEqual(catalog, before_catalog)
        self.assertEqual(info, before_info)

    def test_staging_rejects_old_missing_unknown_extra_or_moved_exports(self):
        for label, exports in INVALID_EXPORTS.items():
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                self.assert_staging_rejected_without_mutation(self.staging_fixture(exports))

    def test_staging_preserves_original_input_guards(self):
        for case in ('unknown-baseline', 'missing-role', 'duplicate-nr', 'starting-bytes',
                     'candidate-changed', 'other-role-exports'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                fixture = self.staging_fixture()
                tree, catalog, info, replacements = fixture
                rows = catalog['components'][0]['files']
                nr = next(row for row in rows if row['source'] == self.builder.ROUTES['nr-runtime'])
                if case == 'unknown-baseline':
                    nr['exports_sha256'] = 'f' * 64
                elif case == 'missing-role':
                    del replacements['host']
                elif case == 'duplicate-nr':
                    rows.append(copy.deepcopy(nr))
                elif case == 'starting-bytes':
                    (tree / nr['source']).write_bytes(b'changed original')
                elif case == 'candidate-changed':
                    replacements['nr-runtime'][0].write_bytes(b'changed candidate')
                elif case == 'other-role-exports':
                    candidate, report, _ = replacements['host']
                    candidate.write_bytes(pe_bytes(dll=False))
                    replacements['host'] = (candidate, report, self.builder.common.file_identity(candidate))
                self.assert_staging_rejected_without_mutation(fixture)


if __name__ == '__main__':
    unittest.main()

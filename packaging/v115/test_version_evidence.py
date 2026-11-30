#!/usr/bin/env python3
"""Exercise release version gates before the external PE/build boundary."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('LEMMYLEVNI_TEST_SOURCE', HERE.parents[1]))
HEADER = 'OptiScaler/resource.h'
HELPER = 'tools/pe_version.py'
SHARED_RC = 'tools/pe-version-resource.rc.in'
CORE_RC = 'OptiScaler/OptiScaler.rc'
CARRIER_RC = 'OptiScaler/dlssnr/transport/DanielNrFfxIdentity.rc.in'
ROLE_RESOURCES = {
    'core': CORE_RC, 'nr': SHARED_RC, 'native': SHARED_RC,
    'host': SHARED_RC, 'dxgi': SHARED_RC, 'd3d9': SHARED_RC,
    'opengl32': SHARED_RC, 'daniel-carrier': CARRIER_RC, 'nr-replay': SHARED_RC,
}


class PeBoundaryReached(RuntimeError):
    """Only the version/provenance boundary is under test; no product is built."""


class VersionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v115-version-evidence-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        spec = importlib.util.spec_from_file_location('v115_version_evidence_tests', Path(os.environ.get('LEMMYLEVNI_TEST_RUNNERS', HERE)) / 'evidence.py')
        self.ev = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.ev)
        self.versions = self.ev.load('v115_real_version_helper_tests', SOURCE / HELPER)
        self.index = 0

    def fixture(self, role, text='1.1.5', fixed='1, 1, 5, 0', marker='release-1.1.5', duplicate=False):
        self.index += 1
        root = self.root / str(self.index)
        repo, builds = root / 'source', root / 'builds'
        header = f'#define VER_FORK_VERSION "{text}"\n#define VER_FORK_FILE_VERSION {fixed}\n'
        if marker is not None:
            line = f'#define VER_FORK_RELEASE_BUILD "{marker}"\n'
            header += line * (2 if duplicate else 1)
        script = self.ev.SCRIPTS[role]
        inputs = {HEADER: header.encode(), HELPER: (SOURCE / HELPER).read_bytes(),
                  SHARED_RC: b'shared resource fixture\n', CORE_RC: b'core resource fixture\n',
                  CARRIER_RC: b'carrier resource fixture\n', script: b'recipe boundary fixture\n'}
        for name, content in inputs.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        hashes = {name: hashlib.sha256(content).hexdigest() for name, content in inputs.items()}
        snapshot = {'revision': 'a' * 40, 'files': hashes}
        binary = builds / self.ev.BUILD_FILES[role]
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b'PE boundary fixture; not a product binary\n')
        identity = {'bytes': binary.stat().st_size, 'sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
                    'architecture': 'x64', 'exports_sha256': 'b' * 64}
        version_sources = {name: hashes[name] for name in (HEADER, HELPER, ROLE_RESOURCES[role])}
        source_inputs = dict(version_sources, **{script: hashes[script]})
        report = dict(identity, passed=True, full_clean_build=True, source_matches_revision=True,
                      source_unchanged=True, source_revision=snapshot['revision'],
                      build_script_sha256=hashes[script], commands=[{'exit_code': 0}],
                      source_manifest_sha256=self.ev.snapshot_digest(snapshot),
                      source_manifest_sha256_after=self.ev.snapshot_digest(snapshot),
                      source_sha256=source_inputs, source_sha256_after=source_inputs,
                      version_source_sha256=version_sources)
        if role in ('core', 'nr', 'native'):
            report['compiled_translation_units'] = {'core': 285, 'nr': 7, 'native': 42}[role]
        if role == 'core':
            for name in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders'):
                report[name] = {'passed': True}
        if role == 'native':
            report.update(release_evidence=True, source_built_native_routes=True)
        recipe = SimpleNamespace(local_sources=lambda path: source_inputs,
                                 source_hashes=lambda path, kind: source_inputs,
                                 validate_recipe=lambda report, kind: None)
        return SimpleNamespace(role=role, script=script, repo=repo, builds=builds, binary=binary,
                               report=report, snapshot=snapshot, identity=identity, recipe=recipe)

    def run_gate(self, case):
        (case.binary.parent / 'build-result.json').write_text(json.dumps(case.report), encoding='utf-8')

        def load(name, path):
            return self.versions if Path(path) == case.repo / HELPER else case.recipe

        # Do not fake the header parser, source hashing, snapshot, report or release gate.
        # External compile/PE work is outside these tests and forbidden during scratch preparation.
        with patch.object(self.ev, 'SCRIPTS', {case.role: case.script}), \
                patch.object(self.ev, 'load', side_effect=load), \
                patch.object(self.versions, 'verify_pe', side_effect=PeBoundaryReached):
            self.ev.validate_builds(case.repo, case.builds, case.snapshot, {},
                                    SimpleNamespace(file_identity=lambda path: case.identity))

    def test_exact_real_resource_dependency_for_each_builder_reaches_pe_validation(self):
        for role in ROLE_RESOURCES:
            with self.subTest(role=role):
                try:
                    self.run_gate(self.fixture(role))
                except PeBoundaryReached:
                    pass
                except RuntimeError as error:
                    self.fail(str(error))
                else:
                    self.fail('PE validation was bypassed')

    def test_omitted_resource_dependency_is_rejected_for_each_builder(self):
        for role, resource in ROLE_RESOURCES.items():
            with self.subTest(role=role):
                case = self.fixture(role)
                del case.report['version_source_sha256'][resource]
                with self.assertRaisesRegex(RuntimeError, 'Version source provenance differs'):
                    self.run_gate(case)

    def test_extra_dependency_cannot_turn_exact_provenance_into_a_subset_check(self):
        for role in ROLE_RESOURCES:
            with self.subTest(role=role):
                case = self.fixture(role)
                case.report['version_source_sha256']['unrelated.rc'] = 'c' * 64
                with self.assertRaisesRegex(RuntimeError, 'Version source provenance differs'):
                    self.run_gate(case)

    def test_resource_from_another_role_is_rejected(self):
        for role, resource in ROLE_RESOURCES.items():
            with self.subTest(role=role):
                case = self.fixture(role)
                del case.report['version_source_sha256'][resource]
                wrong = SHARED_RC if resource != SHARED_RC else CORE_RC
                case.report['version_source_sha256'][wrong] = case.snapshot['files'][wrong]
                with self.assertRaisesRegex(RuntimeError, 'Version source provenance differs'):
                    self.run_gate(case)

    def test_version_hash_must_also_match_the_frozen_source_snapshot(self):
        case = self.fixture('core')
        case.snapshot['files'][CORE_RC] = 'd' * 64
        digest = self.ev.snapshot_digest(case.snapshot)
        case.report.update(source_manifest_sha256=digest, source_manifest_sha256_after=digest)
        with self.assertRaisesRegex(RuntimeError, 'Version source provenance differs'):
            self.run_gate(case)

    def test_self_consistent_other_release_versions_are_rejected(self):
        for text, fixed in (('1.1.2', '1, 1, 2, 0'), ('1.1.3', '1, 1, 3, 0'), ('1.1.4', '1, 1, 4, 0')):
            with self.subTest(text=text):
                case = self.fixture('core', text=text, fixed=fixed)
                self.assertEqual(self.versions.read_version(case.repo)['text'], text)
                with self.assertRaisesRegex(RuntimeError, 'Release requires fork version 1.1.5'):
                    self.run_gate(case)

    def test_wrong_release_marker_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, 'Release build marker differs'):
            self.run_gate(self.fixture('core', marker='release-1.1.2'))

    def test_missing_release_marker_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, 'Release build marker differs'):
            self.run_gate(self.fixture('core', marker=None))

    def test_duplicate_release_marker_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, 'Release build marker differs'):
            self.run_gate(self.fixture('core', duplicate=True))


if __name__ == '__main__':
    unittest.main()

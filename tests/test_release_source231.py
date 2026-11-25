#!/usr/bin/env python3
"""2.3.1 release identity, installer byte pins and evidence rejection boundaries."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CURRENT_RESOURCE = '#define VER_FORK_VERSION "2.3.1"\n#define VER_FORK_RELEASE_BUILD "final"\n'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


def commit(repo, message):
    git(repo, 'add', '-A')
    git(repo, '-c', 'user.name=Release Test', '-c', 'user.email=release@example.invalid',
        '-c', 'commit.gpgSign=false', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', message)
    return git(repo, 'rev-parse', 'HEAD')


def call(*args):
    return subprocess.run([sys.executable, '-B', *map(str, args)], capture_output=True, text=True,
                          env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})


def exported_pe(base, exports):
    data = bytearray(base)
    struct.pack_into('<II', data, 0x98 + 112, 0x1100, 0x300)
    struct.pack_into('<IIHH7I', data, 0x300, 0, 0, 0, 0, 0, 1, len(exports), len(exports),
                     0x1130, 0x1160, 0x1190)
    cursor = 0x400
    for index, name in enumerate(exports):
        struct.pack_into('<I', data, 0x330 + 4 * index, 0x1000)
        struct.pack_into('<I', data, 0x360 + 4 * index, cursor + 0xe00)
        struct.pack_into('<H', data, 0x390 + 2 * index, index)
        encoded = name.encode('ascii') + b'\0'
        data[cursor:cursor + len(encoded)] = encoded
        cursor += len(encoded)
    return bytes(data)


def with_version_resource(base, value):
    data = bytearray(base)
    struct.pack_into('<H', data, 0x86, 2)
    offset = 0x98 + 240 + 40
    data[offset:offset + 8] = b'.rsrc\0\0\0'
    struct.pack_into('<4I', data, offset + 8, len(value), 0x2000, 0x200, 0x1200)
    data.extend(value.ljust(0x200, b'\0'))
    return bytes(data)


class Release231(unittest.TestCase):
    def setUp(self):
        path = ROOT / "packaging/v231/build.py"
        self.assertTrue(path.is_file(), "2.3.1 release builder is missing")
        self.builder = load("release231_under_test", path)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)
        # Historical gates use an explicit historical header. The live product
        # may advance without changing this release builder expectation.
        self.release_root = self.tree / 'release-source'
        self.release_header = self.release_root / 'OptiScaler/resource.h'
        put(self.release_header, CURRENT_RESOURCE.encode())
        self.setup_archive = self.tree / 'vendor-setup.zip'
        self.setup_archive.write_bytes(b'controlled vendor installer archive')
        setup_pins = patch.multiple(self.builder.daniel_setup,
                                   ARCHIVE_BYTES=self.setup_archive.stat().st_size,
                                   ARCHIVE_SHA256=sha(self.setup_archive))
        setup_pins.start()
        self.addCleanup(setup_pins.stop)

    def test_current_and_historical_version_gates_remain_exact(self):
        self.assertEqual(self.builder.release_version(self.release_header), "2.3.1")
        self.assertEqual(self.builder.RELEASE_BUILD, "final")
        header = self.tree / "resource.h"
        header.write_text('#define VER_FORK_VERSION "2.1.0"\n')
        with self.assertRaisesRegex(RuntimeError, "exactly 2.3.1"):
            self.builder.release_version(header)
        previous = load("release21_exact_gate", ROOT / "packaging/v21/build.py")
        self.assertEqual(previous.release_version(header), "2.1.0")
        with self.assertRaisesRegex(RuntimeError, "exactly 2.1.0"):
            previous.release_version()
        for candidate in ('', '#define VER_FORK_RELEASE_BUILD "candidate.1"\n',
                          '#define VER_FORK_RELEASE_BUILD "candidate.2"\n',
                          '#define VER_FORK_RELEASE_BUILD "candidate.3"\n',
                          CURRENT_RESOURCE.splitlines(keepends=True)[1] * 2):
            header.write_text('#define VER_FORK_VERSION "2.3.1"\n' + candidate)
            with self.subTest(candidate=candidate), self.assertRaisesRegex(RuntimeError, 'final'):
                self.builder.release_version(header)

    def test_previous_full_release_cannot_be_relabelled_as_231(self):
        previous = load("release23_historical_exact", ROOT / "packaging/v23/build.py")
        header = self.tree / "previous-resource.h"
        header.write_text('#define VER_FORK_VERSION "2.3.0"\n#define VER_FORK_RELEASE_BUILD "final"\n')
        self.assertEqual(previous.release_version(header), "2.3.0")
        with self.assertRaisesRegex(RuntimeError, "exactly 2.3.1"):
            self.builder.release_version(header)
        with self.assertRaisesRegex(RuntimeError, "exactly 2.3.0"):
            previous.release_version(self.release_header)

    def source_repo(self, header=CURRENT_RESOURCE):
        repo = self.tree / 'source'
        repo.mkdir()
        git(repo, 'init', '-q')
        git(repo, 'config', 'core.autocrlf', 'false')
        put(repo / 'OptiScaler/resource.h', header.encode())
        put(repo / '.github/workflows/birim-testleri.yml',
            b'jobs:\n  test:\n    steps:\n      - name: tiny real workflow\n        run: echo executed-from-selected-source\n')
        put(repo / 'third_party/mochizuki/LICENSE', (ROOT / 'third_party/mochizuki/LICENSE').read_bytes())
        return repo, commit(repo, 'Selected source')

    def test_committed_crlf_release_header_keeps_exact_snapshot_bytes(self):
        text = CURRENT_RESOURCE.replace('\n', '\r\n')
        repo, revision = self.source_repo(text)
        header = repo / 'OptiScaler/resource.h'
        committed = subprocess.check_output(['git', '-C', str(repo), 'show', f'{revision}:OptiScaler/resource.h'])
        self.assertEqual(committed, text.encode())
        snapshot = self.builder.identity.source_snapshot(repo)
        self.assertEqual(self.builder.release_version(header, snapshot=snapshot), '2.3.1')
        header.write_bytes(CURRENT_RESOURCE.encode())
        with self.assertRaisesRegex(RuntimeError, 'resource differs from the validated source snapshot'):
            self.builder.release_version(header, snapshot=snapshot)

    def test_cpu_runner_stamps_exact_current_selected_git_source(self):
        repo, revision = self.source_repo()
        out = self.tree / 'cpu'
        result = call(ROOT / 'packaging/v231/run_cpu.py', '--repo', repo, '--out', out)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / 'results.json').read_bytes())
        self.assertEqual((report['version'], report['source_commit'], report['passed']), ('2.3.1', revision, True))
        self.assertIn('executed-from-selected-source', (out / '01.log').read_text())

    def test_cpu_runner_rejects_historical_selected_git_source_before_running(self):
        repo, _ = self.source_repo('#define VER_FORK_VERSION "2.1.0"\n')
        out = self.tree / 'cpu'
        result = call(ROOT / 'packaging/v231/run_cpu.py', '--repo', repo, '--out', out)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exactly 2.3.1', result.stderr)
        self.assertFalse(out.exists())

    def test_installer_selection_patch_matches_actual_23_bytes(self):
        folder = self.tree / "installer/h024"
        folder.mkdir(parents=True)
        fixtures = ROOT / "packaging/v20/tests/fixtures"
        for name in ("assets.ps1", "components.ps1"):
            shutil.copyfile(fixtures / ("base164-" + name), folder / name)
        self.builder.patch_installer_model_aliases(self.tree)
        record = self.builder.patch_installer_model_selection(self.tree)
        path = folder / "components.ps1"
        path.write_bytes(path.read_bytes().replace(b"1.6.4", b"2.3.1"))
        self.assertEqual(sha(path), "2f6696efd7a47bd871eb5f4b8e0a27dc1d9175482abf267d1df5c3c522cb2e16")
        evidence = self.tree / "evidence/2.3.1/installer-model-selection.patch.json"
        evidence.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "packaging/v231/installer-model-selection.patch.json", evidence)
        self.builder.verify_model_selection(self.tree, record)
        path.write_bytes(path.read_bytes().replace(b"2.3.1", b"2.1.0"))
        with self.assertRaisesRegex(RuntimeError, "Model selection packaged target differs"):
            self.builder.verify_model_selection(self.tree, record)

    def test_cpu_gate_rejects_old_version_and_modified_log(self):
        workflow = self.tree / "workflow.yml"
        workflow.write_text("jobs:\n  test:\n    steps:\n      - name: real test\n        run: |\n          exit 0\n")
        script, log = self.tree / "01.sh", self.tree / "01.log"
        script.write_text("exit 0\n")
        log.write_text("actual execution\n")
        revision, snapshot = "a" * 40, "b" * 64
        report = dict(schema=1, version="2.1.0", passed=True, fixture=False,
                      source_commit=revision, source_unchanged=True, source_manifest_sha256=snapshot,
                      source_manifest_sha256_after=snapshot, workflow_sha256=sha(workflow),
                      steps=[dict(name="real test", exit=0, script=script.name, script_sha256=sha(script),
                                  log=log.name, log_sha256=sha(log))])

        def verify():
            self.builder.validate_cpu_report(report, revision, self.tree,
                                             expected_source_digest=snapshot, workflow=workflow)

        with self.assertRaisesRegex(RuntimeError, "CPU report release version differs"):
            verify()
        report["version"] = "2.3.1"
        verify()
        log.write_text("replaced after execution\n")
        with self.assertRaisesRegex(RuntimeError, "CPU evidence file changed"):
            verify()

    def test_relabelled_21_upgrade_input_is_rejected(self):
        installer = load("release231_installer_preflight_test", ROOT / "packaging/v231/test_install.py")
        target = self.tree / "installer/release-manifest.json"
        target.parent.mkdir(parents=True)
        target.write_text('{"version":"2.1.0","release_build":"recovery.1","package_kind":"full"}')
        with self.assertRaisesRegex(RuntimeError, "2.1.0 upgrade baseline identity differs"):
            installer.verify_base21(self.tree)

    def test_nr_export_extension_requires_the_pinned_base(self):
        catalog = {"components": [{"files": [
            {"source": self.builder.ROUTES["nr-runtime"], "exports_sha256": "0" * 64}
        ]}]}
        with self.assertRaisesRegex(RuntimeError, "NR baseline export contract differs"):
            self.builder.catalog_with_idle_exports(catalog)
        catalog["components"][0]["files"][0]["exports_sha256"] = \
            "29b5e51d178982de1a38952548e729d7875e5f1b844503802276e5bc468f6966"
        updated = self.builder.catalog_with_idle_exports(catalog)
        self.assertEqual(updated["components"][0]["files"][0]["exports_sha256"],
                         "ddf0fa03926d8bb339b0a1313deba31d38aa7a1a22ea4bac8ea93ce44b751269")
        self.assertEqual(catalog["components"][0]["files"][0]["exports_sha256"],
                         "29b5e51d178982de1a38952548e729d7875e5f1b844503802276e5bc468f6966")

    def build_fixture(self, snapshot=None):
        b = self.builder
        legacy = b.legacy
        pe = load('pe_fixture23', ROOT / 'packaging/v164/test_builder.py').pe
        identity = load('source_fixture23', ROOT / 'packaging/h025/rebuild/source_identity.py')
        shader, bytecode = load('shader_fixture23', ROOT / 'tools/build-f5-smooth-shader.py').read_checked(ROOT)
        match, match_bytecode = load('match_fixture23', ROOT / 'tools/build-f5-smooth-shader.py').read_checked(ROOT, 'Match')
        if snapshot is None:
            snapshot = dict(schema=1, revision='a' * 40, files={'OptiScaler/source.cpp': 'b' * 64,
                            'OptiScaler/resource.h': sha(self.release_header)})
        rev = snapshot['revision']
        digest = identity.snapshot_digest(snapshot)
        args = SimpleNamespace(base=self.tree / 'base', out=self.tree / 'package',
                               addon=self.tree / 'addon', tests=self.tree / 'cpu.json',
                               daniel_setup=self.setup_archive)
        b.write(args.tests, {})
        catalog, info = {'components': [{'files': []}]}, {'x86_transport': []}
        # This historical release adds ordinal 8 to the seven-export baseline.
        # Its fixture must stay pinned when the current linker definition advances.
        exports = (
            'LmxxfNrGetApi', 'MochizukiNrGetControlDefaults', 'MochizukiNrGetFeatures',
            'MochizukiNrGetInfo', 'MochizukiNrPipelineCheckW', 'MochizukiNrSetControls',
            'MochizukiNrSetExposure', 'MochizukiNrReleaseIdle',
        )
        recipes = {'core': 'packaging/h025/rebuild/build-optiscaler-cross.py',
                   'nr-runtime': 'packaging/h025/rebuild/build-mochizuki-cross.py',
                   'host': 'tools/build-dx9-host-cross.py',
                   **{kind: 'tools/build-dxgi-proxy-cross.py' for kind in legacy.PROXIES}}
        host = load('host_fixture23', ROOT / recipes['host'])
        proxy = load('proxy_fixture23', ROOT / recipes['dxgi'])
        for role, relative in b.ROUTES.items():
            folder = self.tree / role
            setattr(args, {'core': 'core', 'host': 'host_build', 'nr-runtime': 'nr_runtime_build'}.get(
                role, role + '_proxy_build'), folder)
            binary = folder / Path(relative).name
            image = pe(0x14c if role in legacy.PROXIES else 0x8664, role != 'host')
            original = exported_pe(image, exports[:-1]) if role == 'nr-runtime' else image
            replacement = exported_pe(image, exports) if role == 'nr-runtime' else image + b'rebuilt'
            if role == 'core':
                # Include old numeric-only markers to exercise the newly required candidate strings.
                resource = 'ProductVersion\0' + '2.3.1 final-lemmylevni (aaaaaaaaaaaa)\0'
                replacement = with_version_resource(image, resource.encode('utf-16-le'))
                replacement += (b'Lemmylevni 2.3.1\0' + b'2.3.1-lemmylevni\0' +
                                b'Lemmylevni 2.3.1 final\0' + bytecode + match_bytecode)
            put(args.base / relative, original)
            put(binary, replacement)
            row = dict(source=relative, path=binary.name, **b.common.file_identity(args.base / relative))
            catalog['components'][0]['files'].append(row)
            if role not in ('core', 'nr-runtime'):
                info['x86_transport'].append(dict(path=relative, **b.common.file_identity(args.base / relative)))
            report = dict(passed=True, source_revision=rev, sha256=sha(binary), bytes=binary.stat().st_size,
                          source_matches_revision=True, source_unchanged=True,
                          build_script_sha256=sha(ROOT / recipes[role]))
            if role in ('core', 'nr-runtime'):
                report.update(full_clean_build=True, source_manifest_sha256=digest,
                              source_manifest_sha256_after=digest, source_file_count=len(snapshot['files']))
                b.write(folder / 'source-manifest.json', snapshot)
            else:
                hashes = host.local_sources(ROOT) if role == 'host' else proxy.source_hashes(ROOT, role)
                report.update(source_sha256=hashes, source_sha256_after=hashes, proxy_kind=role)
            if role == 'nr-runtime':
                report.update(source_commit=rev, compiled_translation_units=6, native_runtime_dll_only=True,
                              upstream_recipe_sha256=sha(ROOT / 'tools/build-mochizuki-runtime.cmd'))
            if role == 'core':
                report['f5_smooth_shader'] = dict(shader, passed=True, shader_compiled=True, source_unchanged=True)
                report['f5_match_shader'] = dict(match, passed=True, shader_compiled=True, source_unchanged=True)
            b.write(folder / 'build-result.json', report)
        b.write(args.base / 'installer/components.json', catalog)
        b.write(args.base / 'BUILD-INFO.json', info)
        proxy_pins = [f"'{role}.dll'='{sha(args.base / b.ROUTES[role])}'" for role in legacy.PROXIES]
        put(args.base / 'installer/h024/layout.ps1', ('$pins=@{' + ';'.join(proxy_pins) + '}').encode())
        legacy.seal(args.base, dict(version=b.BASE_VERSION, source_revision=b.BASE_REVISION,
                                    package_kind='full', runtime=[]))
        return args, snapshot, catalog

    def collect_fixture(self, args, snapshot, catalog):
        legacy = self.builder.legacy
        with self.fixture_source(legacy, snapshot):
            return legacy.collect_builds(args, catalog)

    def fixture_source(self, legacy, snapshot):
        actual_loader = legacy.load

        def load_snapshot(name, path):
            if name == 'release164_source_snapshot':
                return SimpleNamespace(source_snapshot=lambda _: snapshot)
            return actual_loader(name, path)

        return patch.multiple(legacy, support=SimpleNamespace(require_source=lambda _: None), load=load_snapshot)

    def test_assembly_stages_the_same_verified_nr_export_catalog(self):
        b = self.builder
        args, snapshot, _ = self.build_fixture()

        class Staged(Exception):
            pass

        def check_staged(tree, catalog, *_):
            runtime = b.ROUTES['nr-runtime']
            self.assertEqual((tree / runtime).read_bytes(), (args.nr_runtime_build / Path(runtime).name).read_bytes())
            self.assertEqual(b.common.file_identity(tree / runtime)['exports_sha256'], b.NR_IDLE_EXPORTS)
            self.assertEqual(b.common.file_identity(args.base / runtime)['exports_sha256'], b.NR_BASE_EXPORTS)
            row, = (row for component in catalog['components'] for row in component['files']
                    if row['source'] == runtime)
            self.assertEqual(row['exports_sha256'], b.NR_IDLE_EXPORTS)
            raise Staged

        with patch.multiple(b.release20,
                            BASE_MANIFEST_SHA256=sha(args.base / 'installer/release-manifest.json'),
                            BASE_CRITICAL_SHA256=sha(args.base / 'installer/critical-files.txt')), \
                patch.object(b.legacy, 'preserve_history'), patch.object(b, 'validate_cpu_report'), \
                patch.object(b, 'read_provider_archive', return_value={}), \
                patch.object(b, 'stage_provider', side_effect=check_staged), \
                patch.object(b, 'ROOT', self.release_root), \
                self.fixture_source(b.legacy, snapshot):
            with self.assertRaises(Staged):
                b.assemble(args)

    def test_collect_rejects_an_old_build_report(self):
        b = self.builder
        args, snapshot, catalog = self.build_fixture()
        catalog = b.catalog_with_idle_exports(catalog)
        self.collect_fixture(args, snapshot, catalog)
        path = args.host_build / 'build-result.json'
        report = b.read(path)
        b.write(path, dict(report, source_revision='49b8f907420b9a9226ffa72c8ba481f60d01c7e3'))
        with self.assertRaisesRegex(RuntimeError, 'host build identity mismatch'):
            self.collect_fixture(args, snapshot, catalog)

    def test_collect_rejects_a_pe_modified_after_the_build_report(self):
        b = self.builder
        args, snapshot, catalog = self.build_fixture()
        catalog = b.catalog_with_idle_exports(catalog)
        self.collect_fixture(args, snapshot, catalog)
        binary = args.host_build / Path(b.ROUTES['host']).name
        binary.write_bytes(binary.read_bytes() + b'changed after build')
        with self.assertRaisesRegex(RuntimeError, 'host build identity mismatch'):
            self.collect_fixture(args, snapshot, catalog)

    def test_match_receipt_and_linked_bytecode_are_required(self):
        b = self.builder
        args, snapshot, catalog = self.build_fixture()
        catalog = b.catalog_with_idle_exports(catalog)
        self.collect_fixture(args, snapshot, catalog)
        result = args.core / 'build-result.json'
        original = b.read(result)
        for key, value in (('passed', 1), ('shader_compiled', False), ('source_unchanged', False),
                           ('entrypoint', 'Smooth'), ('profile', 'cs_6_0'), ('bytecode_sha256', '0' * 64)):
            with self.subTest(key=key):
                report = json.loads(json.dumps(original))
                report['f5_match_shader'][key] = value
                b.write(result, report)
                with self.assertRaisesRegex(RuntimeError, 'core Match shader'):
                    self.collect_fixture(args, snapshot, catalog)
        report = json.loads(json.dumps(original))
        del report['f5_match_shader']
        b.write(result, report)
        with self.assertRaisesRegex(RuntimeError, 'core Match shader'):
            self.collect_fixture(args, snapshot, catalog)
        binary = args.core / Path(b.ROUTES['core']).name
        _, bytecode = load('match_negative23', ROOT / 'tools/build-f5-smooth-shader.py').read_checked(ROOT, 'Match')
        binary.write_bytes(binary.read_bytes().replace(bytecode, b'\0' * len(bytecode)))
        b.write(result, dict(original, sha256=sha(binary)))
        with self.assertRaisesRegex(RuntimeError, 'core Match shader'):
            self.collect_fixture(args, snapshot, catalog)

    def test_core_gate_requires_candidate_rc_value_and_menu_in_the_pe(self):
        b = self.builder
        args, snapshot, catalog = self.build_fixture()
        catalog = b.catalog_with_idle_exports(catalog)
        self.collect_fixture(args, snapshot, catalog)
        binary = args.core / Path(b.ROUTES['core']).name
        result = args.core / 'build-result.json'
        good = binary.read_bytes()
        report = b.read(result)
        for value, diagnostic in (
                (b'Lemmylevni 2.3.1 final\0', 'core candidate menu title differs'),
                ('2.3.1 final-lemmylevni ('.encode('utf-16-le'), 'core candidate ProductVersion differs')):
            with self.subTest(diagnostic=diagnostic):
                binary.write_bytes(good.replace(value, b'\0' * len(value)))
                b.write(result, dict(report, sha256=sha(binary)))
                with self.assertRaisesRegex(RuntimeError, diagnostic):
                    self.collect_fixture(args, snapshot, catalog)

    def installer_fixture(self, package_revision, snapshot):
        b = self.builder
        package, baseline = self.tree / 'package-input', self.tree / 'baseline'
        info = dict(product_version='2.3.1', release_build='final', source_revision=package_revision,
                    binary_source_revision=package_revision, original_21_tree_verified=False, runtime_rows=0,
                    base_package_sha256=b.BASE_PACKAGE_SHA256,
                    installer_base_package_sha256=b.BASE_PACKAGE_SHA256,
                    base_release_package_sha256=b.BASE_PACKAGE_SHA256)
        info['daniel_integration'] = dict(runtime_bundled=False, user_runtime_updated=False,
                                          setup_companion=b.daniel_setup.stage(self.setup_archive, package))
        b.write(package / 'BUILD-INFO.json', info)
        b.write(package / 'installer/h024/payload.json', info)
        b.write(package / 'installer/components.json', dict(source_revision=package_revision))
        b.write(package / b.EVIDENCE / 'source-manifest.json', snapshot)
        b.write(baseline / 'BUILD-INFO.json', {'product_version': '2.1.0'})
        put(package / 'SOURCE_REVISION.txt', (package_revision + '\n').encode())
        put(package / 'Licenses/Mochizuki/LICENSE.txt', (ROOT / 'third_party/mochizuki/LICENSE').read_bytes())
        for name in b.RECOVERY_NOTES:
            put(package / name, (b.RECOVERY_DOCS / name).read_bytes())
        b.legacy.seal(package, dict(version='2.3.1', release_build='final', package_kind='full',
                                    source_revision=package_revision, runtime=[], base_package_sha256=b.BASE_PACKAGE_SHA256,
                                    base_release_package_sha256=b.BASE_PACKAGE_SHA256))
        self.assertEqual(b.legacy.verify_seal(package)['source_revision'], package_revision)
        return package, baseline

    def test_verify_package_requires_every_sealed_report_copy(self):
        b = self.builder
        repo, revision = self.source_repo()
        snapshot = b.frozen_source_snapshot(repo)
        args, _, catalog = self.build_fixture(snapshot)
        catalog = b.catalog_with_idle_exports(catalog)
        _, builds, _ = self.collect_fixture(args, snapshot, catalog)
        package, _ = self.installer_fixture(revision, snapshot)
        evidence = package / b.EVIDENCE
        info = b.read(package / 'BUILD-INFO.json')
        manifest = b.read(package / 'installer/release-manifest.json')
        catalog['components'][0]['id'] = 'rebuilt'
        catalog['source_revision'] = revision
        info['builds'] = {}
        copies = []
        for role, (binary, report, identity) in builds.items():
            relative = b.ROUTES[role]
            put(package / relative, binary.read_bytes())
            row, = (r for r in catalog['components'][0]['files'] if r['source'] == relative)
            row.update(identity)
            info['builds'][role] = report
            path = evidence / (role + '-build.json')
            b.write(path, report)
            copies.append(path)

        anr_rows, pins = [], []
        for i in range(32):
            name = f'fixture-{i}.txt'
            asset = package / 'bundled' / name
            put(asset, name.encode())
            pins.append(dict(destination=name, sha256=sha(asset)))
            anr_rows.append(dict(source='bundled/' + name, **b.common.file_identity(asset)))
        catalog['components'].append(dict(id='anr', version='V.B20', files=anr_rows))
        provider_lock = dict(files=pins[:30], notices=pins[30:])
        b.write(package / 'installer/components.json', catalog)

        # Reproduce the historical installer bytes through the original adapter.
        folder = package / 'installer/h024'
        for name in ('components.ps1', 'transaction.ps1'):
            shutil.copyfile(ROOT / 'packaging/h024/overlay/installer/h024' / name, folder / name)
        load('fixture_metadata_adapter', ROOT / 'packaging/v156/build.py').install_metadata_adapter(package)
        transaction = folder / 'transaction.ps1'
        transaction.write_bytes(transaction.read_bytes().replace(b'1.5.6', b'1.6.4'))
        preservation = b.patch_installer_user_files(package)
        for name in ('components.ps1', 'assets.ps1'):
            shutil.copyfile(b.SHARED / 'tests/fixtures' / ('base164-' + name), folder / name)
        aliases = b.patch_installer_model_aliases(package)
        selection = b.patch_installer_model_selection(package)
        for path in (transaction, folder / 'components.ps1'):
            path.write_bytes(path.read_bytes().replace(b'1.6.4', b'2.3.1'))
        for path in (b.SELECTION_SPEC, b.SHARED / 'installer-model-aliases.patch.json'):
            shutil.copyfile(path, evidence / path.name)
        preservation['packaged_sha256'] = sha(transaction)

        cpu = evidence / 'cpu'
        executed = call(ROOT / 'packaging/v231/run_cpu.py', '--repo', repo, '--out', cpu)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        copies.append(cpu / 'results.json')
        canonical = package / 'TEST-SONUCLARI.json'
        shutil.copyfile(copies[-1], canonical)
        info.update(source_ancestor='a0674f5098cbf20cd5b397abcad5d9c543c1c973',
                    adapted_upstream='janblade/OptiScaler-F5-DLSSNR-Multipass@956bb7198e819da857710f7f9ace223790a7ba55',
                    windows_gpu_verified=False, stable_release_accepted=False,
                    test_report_sha256=sha(canonical), regression_evidence_directory=(b.EVIDENCE / 'cpu').as_posix(),
                    installer_validation='packaging/v231/test_install.py', installer_user_preservation=preservation,
                    installer_model_aliases=aliases, installer_model_selection=selection,
                    upstream=b.read(b.DEPENDENCY_LOCK), mfg_upgrade={})
        b.write(evidence / 'upstream-lock.json', info['upstream'])
        for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
            b.write(package / name, info)

        # The verifier reads the tiny source's actual workflow for CPU validation.
        # This fixture isolates six owned binary/report copies. Dependency bytes,
        # exports, notices and routing have their own test_mfg172.py boundary tests.
        with patch.object(b.release20, 'ROOT', repo), patch.object(b.mfg172, 'verify'):
            b.legacy.seal(package, manifest)
            self.assertEqual(b.verify_package(package, snapshot, provider_lock)['source_revision'], revision)
            for path in copies:
                original = path.read_bytes()
                # JSON equality in Python equates true with 1. Changing the
                # report's type must also fail when the replacement is sealed.
                altered = b.read(path)
                self.assertIs(altered['passed'], True)
                altered['passed'] = 1
                for missing in (False, True):
                    with self.subTest(copy=path.name, missing=missing):
                        if missing:
                            path.unlink()
                        else:
                            b.write(path, altered)
                        b.legacy.seal(package, manifest)
                        try:
                            with self.assertRaisesRegex(RuntimeError, 'Evidence report .*' + path.name):
                                b.verify_package(package, snapshot, provider_lock)
                        finally:
                            path.write_bytes(original)

    def installer_preflight(self, repo, package, baseline, expected_error, *, explicit_repo=False):
        installer = load('release231_installer_tested', ROOT / 'packaging/v231/test_install.py')
        argv = ['test_install.py', '--package', str(package), '--base', str(baseline), '--pwsh',
                str(self.tree / 'unused'), '--out', str(self.tree / 'matrix'), '--base-version', '2.1.0']
        if explicit_repo:
            argv += ['--repo', str(repo)]
        default_repo = ROOT if explicit_repo else repo
        with patch.object(sys, 'argv', argv), patch.object(installer.builder, 'ROOT', default_repo), \
                patch.object(installer.builder, 'daniel_setup', self.builder.daniel_setup):
            with self.assertRaisesRegex(RuntimeError, expected_error):
                installer.main()
        self.assertFalse((self.tree / 'matrix/results.json').exists())

    def test_installer_rejects_a_sealed_same_version_package_from_another_revision(self):
        repo, older = self.source_repo()
        source = load('release231_installer_fixture_source', ROOT / 'packaging/h025/rebuild/source_identity.py')
        snapshot = source.source_snapshot(repo)
        put(repo / 'changed.txt', b'different committed snapshot')
        current = commit(repo, 'Intended frozen candidate')
        self.assertNotEqual(older, current)
        package, baseline = self.installer_fixture(older, snapshot)
        self.installer_preflight(repo, package, baseline, 'Release source identities differ')

    def test_installer_rejects_a_sealed_same_revision_package_with_the_wrong_snapshot(self):
        repo, revision = self.source_repo()
        source = load('release231_installer_fixture_source', ROOT / 'packaging/h025/rebuild/source_identity.py')
        snapshot = source.source_snapshot(repo)
        snapshot['files']['OptiScaler/resource.h'] = 'a' * 64
        package, baseline = self.installer_fixture(revision, snapshot)
        self.installer_preflight(repo, package, baseline, 'Release source snapshot differs', explicit_repo=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

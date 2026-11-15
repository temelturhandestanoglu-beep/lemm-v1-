"""Behavior tests use a tiny private package; no release DLL is fabricated."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
import subprocess
import argparse
import ast
import hashlib
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'packaging/v155'))
try:
    import build
except ImportError:
    build = None
spec = importlib.util.spec_from_file_location('fixtures', ROOT / 'packaging/v11/tests/fixtures.py')
fx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fx)
source_spec = importlib.util.spec_from_file_location('builder_source_identity', ROOT / 'packaging/h025/rebuild/source_identity.py')
source_identity = importlib.util.module_from_spec(source_spec)
source_spec.loader.exec_module(source_identity)


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def require_builder(self):
        self.assertIsNotNone(build, '1.5.5 builder missing')

    def test_actual_runtime_build_report_is_accepted_by_package_consumer(self):
        script = ROOT / 'packaging/h025/rebuild/build-mochizuki-cross.py'
        tree = ast.parse(script.read_text())
        reports = [node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'result' for target in node.targets)
                   and isinstance(node.value, ast.Dict)
                   and any(isinstance(key, ast.Constant) and key.value == 'source_commit' for key in node.value.keys)]
        self.assertEqual(len(reports), 1, 'runtime report producer must be unambiguous')
        dll = self.root / 'runtime.dll'
        data = bytearray(fx.pe_bytes(['kernel32.dll'], 0x8664))
        data[0x96:0x98] = (0x2022).to_bytes(2, 'little')
        dll.write_bytes(data)
        (self.root / 'source-files.json').write_text('{}')
        revision = 'a' * 40
        report = eval(compile(ast.Expression(reports[0]), str(script), 'eval'),
                      dict(dll=dll, data=bytes(data), sources=['runtime.cpp'], source_commit=revision,
                           hashlib=hashlib, out=self.root))
        build.check_build(dll, report, revision)

    def test_actual_core_report_explicitly_marks_successful_link(self):
        script = ROOT / 'packaging/h025/rebuild/build-optiscaler-cross.py'
        tree = ast.parse(script.read_text())
        reports = [node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'result' for target in node.targets)
                   and isinstance(node.value, ast.Dict)
                   and any(isinstance(key, ast.Constant) and key.value == 'compiled_translation_units'
                           for key in node.value.keys)]
        self.assertEqual(len(reports), 1)
        dll = self.root / 'OptiScaler.dll'
        data = bytearray(fx.pe_bytes([], 0x8664))
        data[0x96:0x98] = (0x2022).to_bytes(2, 'little')
        dll.write_bytes(data)
        repository = self.root / 'source'
        (repository / 'OptiScaler').mkdir(parents=True)
        (repository / 'OptiScaler/main.cpp').write_text('#include "version.h"\nint version() { return VERSION; }\n')
        (repository / 'OptiScaler/version.h').write_text('#define VERSION 162\n')
        subprocess.run(['git', 'init', '-q', str(repository)], check=True)
        subprocess.run(['git', '-C', str(repository), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(repository), '-c', 'user.email=test@example.invalid',
                        '-c', 'user.name=Test', 'commit', '-qm', 'report source'], check=True)
        source_before = source_identity.source_snapshot(repository)
        source_after = source_identity.source_snapshot(repository)
        revision = source_before['revision']
        manifest_digest = source_identity.snapshot_digest(source_before)
        shader = json.loads(
            (ROOT / 'OptiScaler/legacy_motion/native/F5SmoothShader.json').read_text())
        # Model the completed shader gate; this test checks report propagation.
        f5_smooth_report = dict(
            passed=True, shader_compiled=True, source_unchanged=True,
            **{key: shader[key] for key in
               ('profile', 'entrypoint', 'bytecode_sha256', 'bytes', 'compiler')})
        for clean, reused in [(True, None), (False, None), (False, 'OptiScaler/main.cpp')]:
            with self.subTest(clean=clean, reused=reused):
                report = eval(compile(ast.Expression(reports[0]), str(script), 'eval'),
                              dict(dll=dll, data=bytes(data), hashlib=hashlib, Path=Path, __file__=str(script),
                                   snapshot_digest=source_identity.snapshot_digest,
                                   source_before=source_before, source_after=source_after,
                                   f5_smooth_report=f5_smooth_report,
                                   subprocess=SimpleNamespace(check_output=lambda *a, **k: 'fixture compiler'),
                                   LLVM=self.root, env={}, results=['completed object'], revision=revision,
                                   args=SimpleNamespace(clean=clean, only=None, reuse_objects_except=reused)))
                self.assertIs(report.get('passed'), True, 'patch consumer requires explicit successful build evidence')
                build.check_build(dll, report, revision)
                self.assertEqual(report['source_manifest_sha256'], manifest_digest)
                self.assertEqual(report['source_manifest_sha256_after'], manifest_digest)
                self.assertEqual(report['source_file_count'], 2)
                self.assertIs(report['source_matches_revision'], True)
                self.assertIs(report['source_unchanged'], True)
                self.assertIs(report['full_clean_build'], clean)
                self.assertEqual(report['controlled_incremental_rebuild'], reused)
                self.assertEqual(report['build_script_sha256'], hashlib.sha256(script.read_bytes()).hexdigest())
                self.assertEqual(report['f5_smooth_shader'], f5_smooth_report)

    def test_collision_preserves_existing_output(self):
        self.require_builder()
        output = self.root / 'out'
        output.mkdir()
        (output / 'keep').write_text('user bytes')
        with self.assertRaisesRegex(RuntimeError, 'exists'):
            build.assert_new_output(output)
        self.assertEqual((output / 'keep').read_text(), 'user bytes')

    def test_assembler_rejects_clean_head_change(self):
        spec = importlib.util.spec_from_file_location('assemble155', ROOT / 'packaging/v155/assemble-release.py')
        assembler = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(assembler)
        repository = self.root / 'repository'
        subprocess.run(['git', 'init', '-q', str(repository)], check=True)
        source = repository / 'source.txt'
        for content in ('tested source', 'different clean source'):
            source.write_text(content)
            subprocess.run(['git', '-C', str(repository), 'add', '.'], check=True)
            subprocess.run(['git', '-C', str(repository), '-c', 'user.email=test@example.invalid',
                            '-c', 'user.name=Test', 'commit', '-qm', content], check=True)
            if content == 'tested source':
                revision = subprocess.check_output(['git', '-C', str(repository), 'rev-parse', 'HEAD'], text=True).strip()
                with patch.object(assembler, 'ROOT', repository):
                    assembler.require_clean_source(revision)
        with patch.object(assembler, 'ROOT', repository):
            with self.assertRaisesRegex(ValueError, 'revision'):
                assembler.require_clean_source(revision)

    def test_zip_escape_rejected_before_extraction(self):
        self.require_builder()
        archive = self.root / 'base.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('Lemmylevni-1.5.1/ok', 'ok')
            z.writestr('Lemmylevni-1.5.1/../../escape', 'bad')
        with self.assertRaisesRegex(RuntimeError, 'path'):
            build.extract_base(archive, self.root / 'out')
        self.assertFalse((self.root / 'escape').exists())

    def test_payload_missing_and_tampered_rejected(self):
        self.require_builder()
        data = self.root / 'file'
        data.write_bytes(b'right')
        record = dict(source='file', destination='OptiScaler/streamline/sl.common.dll',
                      artifact='streamline', sha256=build.sha(data))
        build.verify_payload_file(self.root, record)
        data.write_bytes(b'wrong')
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            build.verify_payload_file(self.root, record)
        data.unlink()
        with self.assertRaisesRegex(RuntimeError, 'missing'):
            build.verify_payload_file(self.root, record)

    def test_payload_windows_case_collision_rejected(self):
        self.require_builder()
        records = [dict(destination='OptiScaler/a'), dict(destination='optiscaler/A')]
        with self.assertRaisesRegex(RuntimeError, 'collision'):
            build.unique_destinations(records)

    def test_required_runtime_rejects_empty_anr_placeholder(self):
        self.require_builder()
        with self.assertRaisesRegex(RuntimeError, 'required'):
            build.validate_required_payload([])

    def test_required_runtime_rejects_missing_ngx_signature_carrier(self):
        paths = (build.REQUIRED | {build.ANR_ROOT + 'programs/test/pack.nrx'}) - {
            'OptiScaler/streamline/nvngx_dlss.dll'}
        with self.assertRaisesRegex(RuntimeError, 'nvngx_dlss.dll'):
            build.validate_required_payload([dict(destination=p) for p in paths])

    def test_metadata_rebuilt_from_actual_pe_bytes(self):
        self.require_builder()
        path = self.root / 'real-role.dll'
        data = bytearray(fx.pe_bytes(['kernel32.dll'], 0x8664))
        data[0x96:0x98] = (0x2022).to_bytes(2, 'little')
        path.write_bytes(data)
        info = build.file_identity(path)
        self.assertEqual(info['architecture'], 'x64')
        self.assertEqual(info['bytes'], len(data))
        self.assertEqual(info['sha256'], build.sha(path))
        self.assertEqual(info['exports_sha256'], build.sha_bytes(b''))
        path.write_bytes(b'not a PE')
        with self.assertRaises(RuntimeError):
            build.file_identity(path)

    def test_portable_source_zip_contains_committed_identity(self):
        self.require_builder()
        repository = self.root / 'repository'
        repository.mkdir()
        subprocess.run(['git', 'init', '-q', str(repository)], check=True)
        (repository / 'source.txt').write_text('committed code')
        (repository / 'tools').mkdir()
        (repository / 'tools/nr-replay-136.cpp').write_text('#include "replay_fixture.h"\nint main() { return 0; }\n')
        (repository / 'tools/replay_fixture.h').write_text('// real archive consumer fixture\n')
        for marker in ('SOURCE_REVISION.txt', 'SOURCE-IDENTITY.json', 'SOURCE-SHA256.json'):
            (repository / marker).write_text('stale tracked marker')
        subprocess.run(['git', '-C', str(repository), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(repository), '-c', 'user.email=test@example.invalid', '-c', 'user.name=Test', 'commit', '-qm', 'fixture'], check=True)
        revision = subprocess.check_output(['git', '-C', str(repository), 'rev-parse', 'HEAD'], text=True).strip()
        output = self.root / 'source.zip'
        self.assertTrue(hasattr(build, 'source_archive'), 'portable source archive missing')
        build.source_archive(repository, revision, output)
        newer = self.root / 'source157.zip'
        build.source_archive(repository, revision, newer, version='1.5.7')
        with zipfile.ZipFile(newer) as z:
            self.assertEqual(z.read('Lemmylevni-1.5.7-Kaynak/source.txt'), b'committed code')
            self.assertEqual(json.loads(z.read('Lemmylevni-1.5.7-Kaynak/SOURCE-IDENTITY.json'))['version'], '1.5.7')
        with zipfile.ZipFile(output) as z:
            self.assertEqual(z.read('Lemmylevni-1.5.5-Kaynak/source.txt'), b'committed code')
            identity = json.loads(z.read('Lemmylevni-1.5.5-Kaynak/SOURCE-IDENTITY.json'))
            self.assertEqual(identity['source_revision'], revision)
            self.assertIn('files', identity, 'source hash manifest missing')
            for record in identity['files']:
                self.assertEqual(build.sha_bytes(z.read('Lemmylevni-1.5.5-Kaynak/' + record['path'])), record['sha256'])
            self.assertEqual(z.read('Lemmylevni-1.5.5-Kaynak/SOURCE_REVISION.txt').decode().strip(), revision)
            consumer_identity = json.loads(z.read('Lemmylevni-1.5.5-Kaynak/SOURCE-SHA256.json'))
            self.assertEqual(consumer_identity['revision'], revision)
            extracted = self.root / 'extracted'
            z.extractall(extracted)
        spec = importlib.util.spec_from_file_location('replay_builder', ROOT / 'tools/build-nr-replay-cross.py')
        consumer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(consumer)
        actual, sources = consumer.checked_sources(extracted / 'Lemmylevni-1.5.5-Kaynak', revision)
        self.assertEqual(actual, revision)
        self.assertEqual(set(sources), {'tools/nr-replay-136.cpp', 'tools/replay_fixture.h'})

    def test_full_build_manifest_tracks_actual_inputs_and_direct_install_map(self):
        self.require_builder()
        baseline = self.root / 'base'
        def put(name, data):
            target = baseline / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        binary = bytearray(fx.pe_bytes([], 0x8664))
        binary[0x96:0x98] = (0x2022).to_bytes(2, 'little')
        put('opennr/OptiScaler.dll', bytes(binary))
        put('opennr/MochizukiNrRuntime.dll', bytes(binary))
        put('Teshis/NR-TEKRAR.exe', fx.pe_bytes([], 0x8664))
        put('BUILD-INFO.json', dict(helper_host={}, x86_transport=[], historical_success=True))
        put('TEST-SONUCLARI.json', dict(passed=True, version='old'))
        put('installer/h024/payload.json', dict(historical_success=True))
        put('installer/h024/diagnostics.ps1', b"$x=@{version='1.5'}\n")
        put('installer/tr-TR.json', {'label': 'Lemmylevni 1.5'})
        put('installer/runtime-files.txt', b'MochizukiNrRuntime.dll\toldhash\topennr/MochizukiNrRuntime.dll\n')
        put('installer/components.json', dict(schema=1, components=[dict(id='core', version='old', files=[
            dict(path='@host', source='opennr/OptiScaler.dll', scope='runtime', selector='')])]))
        put('Gecmis-Surum-Notlari.md', b'History\nCurrent: 1.5.1-OKU.md\n')
        put('EK-DOSYALAR/OKU.txt', b'Obsolete manual ANR download instructions')
        archive = self.root / 'base.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            for f in baseline.rglob('*'):
                if f.is_file():
                    z.write(f, 'Lemmylevni-1.5.1/' + f.relative_to(baseline).as_posix())
        payload = self.root / 'payload'
        payload.mkdir()
        destinations = sorted(build.REQUIRED | {build.ANR_ROOT + 'programs/test/pack.nrx'})
        records = []
        for index, destination in enumerate(destinations + ['Licenses/ANR-NOTICE.txt', 'Licenses/Streamline-LICENSE.txt']):
            f = payload / str(index)
            f.write_bytes(bytes(binary) if destination.endswith('.dll') else b'verified vendor bytes')
            records.append(dict(source=f.name, destination=destination,
                                artifact='anr' if '/custom/' in destination or 'ANR-' in destination else 'streamline', sha256=build.sha(f)))
        revision = 'a' * 40
        core = self.root / 'OptiScaler.dll'
        core.write_bytes(bytes(binary) + b'rebuilt')
        report = self.root / 'build.json'
        report.write_text(json.dumps(dict(source_revision=revision, sha256=build.sha(core), passed=True, fixture=True)))
        tests = self.root / 'tests.json'
        tests.write_text(json.dumps(dict(source_revision=revision, passed=False, pending=['physical GPU'])))
        lock = self.root / 'lock.json'
        prerequisite = payload / 'VC_redist.x64.exe'
        # Microsoft's x64 redistributable uses an x86 bootstrapper executable.
        prerequisite.write_bytes(fx.pe_bytes([], 0x14c))
        lock.write_text(json.dumps(dict(schema=1, artifacts=[dict(id='anr', version='V.B15', sha256=build.ANR_SHA256, source_url='https://example.invalid/anr'),
            dict(id='streamline', version='v2.14.16', sha256='b'*64, source_url='https://example.invalid/sl'),
            dict(id='vc-runtime-x64', version='14.50.1.0', sha256=build.sha(prerequisite), source_url='https://example.invalid/vc')],
            files=records[:-2], licenses=records[-2:], prerequisites=[dict(id='vc-runtime-x64', source=prerequisite.name,
            destination='prerequisites/VC_redist.x64.exe', artifact='vc-runtime-x64', sha256=build.sha(prerequisite), minimum_version='14.50.1.0')])))
        output = self.root / 'package'
        args = argparse.Namespace(out=output, source_revision=revision, base_zip=archive, optiscaler=core,
            build_result=report, test_report=tests, payload_root=payload, payload_lock=lock, mochizuki=None)
        with patch.object(build, 'BASE_SHA256', build.sha(archive)):
            with self.assertRaisesRegex(RuntimeError, 'test report'):
                build.build(args)
            self.assertFalse(output.exists())
            tests.write_text(json.dumps(dict(source_revision=revision, passed=True, gpu_executed=False)))
            report.write_text(json.dumps(dict(source_revision=revision, sha256=build.sha(core), passed=True)))
            with self.assertRaisesRegex(RuntimeError, 'replay'):
                build.build(args)
            self.assertFalse(output.exists())
            report.write_text(json.dumps(dict(source_revision=revision, sha256=build.sha(core), passed=True, fixture=True)))
            build.build(args)
        manifest = json.loads((output / 'installer/release-manifest.json').read_text())
        for record in manifest['files']:
            self.assertEqual(build.sha(output / record['path']), record['sha256'])
        runtime = {r['destination']: r for r in manifest['runtime']}
        self.assertIn(build.ANR_ROOT + 'nvngx_dlssg.dll', runtime)
        self.assertTrue(runtime[build.ANR_ROOT + 'nvngx_dlssg.dll']['source'].startswith('bundled/'))
        info = json.loads((output / 'BUILD-INFO.json').read_text())
        self.assertTrue(info['release_validation']['passed'])
        self.assertNotIn('historical_success', info)
        self.assertEqual(info['host_sha256'], build.sha(core))
        self.assertEqual(info['source_revision'], revision)
        for name in ('nr-benchmark-155.py', 'nr-compare-136.py', 'NR-OLCUM-155.md'):
            self.assertTrue((output / 'Olcum-Araclari' / name).is_file(), 'measurement tool missing: ' + name)
        self.assertIn('1.5.5-OKU.md', (output / 'Gecmis-Surum-Notlari.md').read_text())
        self.assertNotIn('Obsolete manual', (output / 'EK-DOSYALAR/OKU.txt').read_text())
        replay = self.root / 'NR-TEKRAR.exe'
        replay.write_bytes(fx.pe_bytes([], 0x8664) + b'new replay')
        replay_report = self.root / 'replay-build.json'
        replay_report.write_text(json.dumps(dict(source_revision=revision, sha256=build.sha(replay), passed=True)))
        report.write_text(json.dumps(dict(source_revision=revision, sha256=build.sha(core), passed=True)))
        args.replay, args.replay_build_result, args.out = replay, replay_report, self.root / 'release'
        with patch.object(build, 'BASE_SHA256', build.sha(archive)):
            replay_report.write_text(json.dumps(dict(source_revision='b'*40, sha256=build.sha(replay), passed=True)))
            with self.assertRaisesRegex(RuntimeError, 'source_revision mismatch'):
                build.build(args)
            replay_report.write_text(json.dumps(dict(source_revision=revision, sha256='0'*64, passed=True)))
            with self.assertRaisesRegex(RuntimeError, 'build identity mismatch'):
                build.build(args)
            self.assertFalse(args.out.exists())
            replay_report.write_text(json.dumps(dict(source_revision=revision, sha256=build.sha(replay), passed=True)))
            build.build(args)
        for name in ('Teshis/NR-TEKRAR.exe', 'Olcum-Araclari/NR-TEKRAR.exe'):
            self.assertEqual(build.sha(args.out / name), build.sha(replay))
        release_info = json.loads((args.out / 'BUILD-INFO.json').read_text())
        self.assertEqual(release_info['nr_replay_build']['sha256'], build.sha(replay))
        self.assertFalse(release_info['fixture_build'])


if __name__ == '__main__':
    unittest.main()

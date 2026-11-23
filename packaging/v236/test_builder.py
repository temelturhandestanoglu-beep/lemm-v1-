"""2.3.1-to-2.3.6 package contracts. Fixture data never qualifies as a release."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile


HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class BaselineContracts(unittest.TestCase):
    def setUp(self):
        self.b = load('v236_test_baseline', HERE / 'baseline.py')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def fixture(self, **change):
        root = self.work / 'baseline'
        info = dict(product_version='2.3.1', release_build='final',
                    source_revision=self.b.REVISION, binary_source_revision=self.b.REVISION)
        for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
            self.b.common.write(root / name, info)
        self.b.common.write(root / 'installer/components.json', dict(source_revision=self.b.REVISION, components=[]))
        put(root / 'SOURCE_REVISION.txt', (self.b.REVISION + '\n').encode())
        put(root / 'user-helper.ps1', b'preserve private models\n')
        manifest = dict(version='2.3.1', release_build='final', source_revision=self.b.REVISION,
                        package_kind='full', runtime=[], **change)
        self.b.contracts.legacy.seal(root, manifest)
        pins = dict(MANIFEST_SHA256=self.b.common.sha(root / 'installer/release-manifest.json'),
                    CRITICAL_SHA256=self.b.common.sha(root / 'installer/critical-files.txt'))
        return root, pins

    def test_valid_pinned_tree_and_rejects_changed_missing_extra_or_linked_files(self):
        root, pins = self.fixture()
        with patch.multiple(self.b, **pins):
            self.assertEqual(self.b.verify_tree(root)['version'], '2.3.1')
            target = root / 'user-helper.ps1'
            original = target.read_bytes()
            target.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError, 'sealed file identity'):
                self.b.verify_tree(root)
            target.unlink()
            with self.assertRaisesRegex(RuntimeError, 'inventory'):
                self.b.verify_tree(root)
            target.write_bytes(original)
            put(root / 'extra.dat', b'extra')
            with self.assertRaisesRegex(RuntimeError, 'inventory'):
                self.b.verify_tree(root)
            (root / 'extra.dat').unlink()
            target.unlink()
            outside = self.work / 'outside'; outside.write_bytes(original)
            target.symlink_to(outside)
            with self.assertRaisesRegex(RuntimeError, 'linked'):
                self.b.verify_tree(root)

    def test_wrong_pin_is_rejected_before_tree_use(self):
        root, pins = self.fixture()
        with self.assertRaisesRegex(RuntimeError, 'baseline manifest'):
            self.b.verify_tree(root)
        with patch.object(self.b, 'MANIFEST_SHA256', pins['MANIFEST_SHA256']):
            with self.assertRaisesRegex(RuntimeError, 'baseline critical'):
                self.b.verify_tree(root)

    def test_resealed_wrong_release_or_source_is_not_the_baseline(self):
        root, pins = self.fixture()
        original = self.b.common.read(root / 'installer/release-manifest.json')
        for delta in (dict(version='2.3.6'), dict(release_build='preview'),
                      dict(source_revision='a' * 40), dict(package_kind='patch')):
            with self.subTest(delta=delta):
                manifest = dict(original, **delta)
                self.b.contracts.legacy.seal(root, manifest)
                pins = dict(MANIFEST_SHA256=self.b.common.sha(root / 'installer/release-manifest.json'),
                            CRITICAL_SHA256=self.b.common.sha(root / 'installer/critical-files.txt'))
                with patch.multiple(self.b, **pins), self.assertRaisesRegex(RuntimeError, 'baseline release'):
                    self.b.verify_tree(root)

    def archive(self, entries):
        archive = self.work / 'base.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            for name, data, mode in entries:
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = mode << 16
                stream.writestr(entry, data)
        return archive

    def extract(self, entries):
        archive = self.archive(entries)
        with patch.multiple(self.b, ARCHIVE_BYTES=archive.stat().st_size,
                            ARCHIVE_SHA256=self.b.common.sha(archive), FILE_COUNT=len(entries),
                            CONTENT_BYTES=sum(len(row[1]) for row in entries)):
            return self.b.extract_archive(archive, self.work / 'out')

    def test_archive_extracts_only_the_exact_root_without_overwrite(self):
        root = self.extract([('Lemmylevni-2.3.1-final/file.dat', b'checked', stat.S_IFREG | 0o644)])
        self.assertEqual((root / 'file.dat').read_bytes(), b'checked')
        with self.assertRaisesRegex(RuntimeError, 'output exists'):
            self.extract([('Lemmylevni-2.3.1-final/file.dat', b'checked', stat.S_IFREG | 0o644)])

    def test_archive_rejects_traversal_wrong_root_link_and_case_collision_before_output(self):
        cases = [
            [('Lemmylevni-2.3.1-final/../escape', b'x', stat.S_IFREG | 0o644)],
            [('other/file', b'x', stat.S_IFREG | 0o644)],
            [('Lemmylevni-2.3.1-final/link', b'target', stat.S_IFLNK | 0o777)],
            [('Lemmylevni-2.3.1-final/File', b'x', stat.S_IFREG | 0o644),
             ('Lemmylevni-2.3.1-final/file', b'y', stat.S_IFREG | 0o644)],
        ]
        for rows in cases:
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                self.extract(rows)
            self.assertFalse((self.work / 'out').exists())

    def test_archive_requires_real_size_and_sha(self):
        archive = self.archive([('Lemmylevni-2.3.1-final/file', b'x', stat.S_IFREG | 0o644)])
        with self.assertRaisesRegex(RuntimeError, 'archive identity'):
            self.b.extract_archive(archive, self.work / 'out')
        self.assertFalse((self.work / 'out').exists())


class AssemblyContracts(unittest.TestCase):
    def setUp(self):
        self.b = load('v236_test_build', HERE / 'build.py')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def test_shared_header_rejects_old_missing_duplicate_and_snapshot_mismatch(self):
        header = self.work / 'resource.h'
        valid = '#define VER_FORK_VERSION "2.3.6"\n#define VER_FORK_RELEASE_BUILD "final"\n'
        header.write_text(valid)
        self.assertEqual(self.b.release.require_release_header(header), '2.3.6')
        for data in (valid.replace('2.3.6', '2.3.1'), valid.replace('final', 'candidate'),
                     valid + '#define VER_FORK_VERSION "2.3.6"\n', ''):
            header.write_text(data)
            with self.subTest(data=data), self.assertRaisesRegex(RuntimeError, 'release'):
                self.b.release.require_release_header(header)
        header.write_text(valid)
        with self.assertRaisesRegex(RuntimeError, 'snapshot'):
            self.b.release.require_release_header(header, {'files': {}})

    def test_carrier_routes_are_exact_and_keep_existing_managed_roots(self):
        original = [{'source': 'opennr/OptiScaler/libxess.dll', 'destination': 'OptiScaler/libxess.dll'}]
        staged = self.b.carrier.runtime_routes(original)
        self.assertEqual(staged[:1], original)
        self.assertEqual([row['destination'] for row in staged[1:]], [
            'OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll',
            'OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll.sha256',
        ])
        self.assertTrue(all(row['source'] == 'opennr/' + row['destination'] for row in staged[1:]))
        self.assertEqual({row['destination'].split('/')[0] for row in staged}, {'OptiScaler'})
        with self.assertRaisesRegex(RuntimeError, 'collides'):
            self.b.carrier.runtime_routes(original + [dict(staged[1], destination=staged[1]['destination'].upper())])

    def test_carrier_digest_sidecar_rejects_stale_or_extra_data(self):
        dll = self.work / 'amd_fidelityfx_dx12.dll'
        dll.write_bytes(b'carrier test bytes')
        sidecar = dll.with_suffix('.dll.sha256')
        sidecar.write_text(digest(dll.read_bytes()) + '\n', encoding='ascii')
        self.b.carrier.verify_sidecar(dll, sidecar)
        sidecar.write_text('0' * 64 + '\n', encoding='ascii')
        with self.assertRaisesRegex(RuntimeError, 'digest'):
            self.b.carrier.verify_sidecar(dll, sidecar)
        sidecar.write_text(digest(dll.read_bytes()) + '\nextra\n', encoding='ascii')
        with self.assertRaisesRegex(RuntimeError, 'digest'):
            self.b.carrier.verify_sidecar(dll, sidecar)

    def test_live_label_derivation_changes_only_version_bytes(self):
        base, target = self.work / 'base', self.work / 'target'
        for name in self.b.LABELS:
            put(base / name, b'private model helper\r\nLemmylevni 2.3.1\r\n')
            put(target / name, (base / name).read_bytes())
        records = self.b.relabel_installer(base, target)
        self.assertEqual(set(records), set(self.b.LABELS))
        for name in self.b.LABELS:
            self.assertEqual((target / name).read_bytes(), (base / name).read_bytes().replace(b'2.3.1', b'2.3.6'))
        self.b.verify_label_derivation(base, target, records)
        path = target / self.b.LABELS[0]; path.write_bytes(path.read_bytes() + b'extra patch')
        with self.assertRaisesRegex(RuntimeError, 'label derivation'):
            self.b.verify_label_derivation(base, target, records)

    def test_live_label_input_without_previous_version_rejects_without_partial_write(self):
        base, target = self.work / 'base', self.work / 'target'
        for name in self.b.LABELS:
            put(base / name, b'Lemmylevni 2.3.1\n')
            put(target / name, b'Lemmylevni 2.3.1\n')
        put(base / self.b.LABELS[-1], b'wrong version')
        with self.assertRaisesRegex(RuntimeError, 'baseline label'):
            self.b.relabel_installer(base, target)
        for name in self.b.LABELS:
            self.assertEqual((target / name).read_bytes(), b'Lemmylevni 2.3.1\n')

    def test_preservation_rejects_changed_old_evidence_private_helpers_missing_and_extra(self):
        base, target = self.work / 'base', self.work / 'target'
        for name, data in (('evidence/2.3.1/log', b'old evidence'),
                           ('installer/h024/model-selection.ps1', b'already migrated'),
                           ('bundled/provider.dat', b'unchanged provider'),
                           ('BUILD-INFO.json', b'old info')):
            put(base / name, data); put(target / name, data)
        inventory = {p.relative_to(base).as_posix(): dict(sha256=digest(p.read_bytes()), bytes=p.stat().st_size)
                     for p in base.rglob('*') if p.is_file()}
        mutable = {'BUILD-INFO.json'}
        put(target / 'BUILD-INFO.json', b'new info')
        self.b.verify_preserved_files(target, inventory, mutable, set())
        helper = target / 'installer/h024/model-selection.ps1'
        helper.write_bytes(b'double migration')
        with self.assertRaisesRegex(RuntimeError, 'preserved'):
            self.b.verify_preserved_files(target, inventory, mutable, set())
        helper.write_bytes(b'already migrated')
        (target / 'evidence/2.3.1/log').unlink()
        with self.assertRaisesRegex(RuntimeError, 'inventory'):
            self.b.verify_preserved_files(target, inventory, mutable, set())
        put(target / 'evidence/2.3.1/log', b'old evidence')
        put(target / 'unexpected.dll', b'not reviewed')
        with self.assertRaisesRegex(RuntimeError, 'inventory'):
            self.b.verify_preserved_files(target, inventory, mutable, set())

    def test_immediate_baseline_does_not_relabel_historical_installer_origin(self):
        previous = dict(base_provenance=dict(version='1.6.4', release_build='D1-preview',
                        source_revision='f' * 40, package_sha256='f' * 64),
                        installer_base_package_sha256='f' * 64, base_installer_source_revision='f' * 40)
        record = self.b.provenance(previous)
        self.assertEqual(record['base_provenance']['version'], '2.3.1')
        self.assertEqual(record['base_package_sha256'], self.b.baseline.ARCHIVE_SHA256)
        self.assertEqual(record['installer_base_package_sha256'], 'f' * 64)
        self.assertEqual(record['base_installer_source_revision'], 'f' * 40)
        self.assertEqual(record['installer_origin'], previous['base_provenance'])
        self.assertEqual(previous['base_provenance']['version'], '1.6.4')

    def test_cpu_gate_uses_current_workflow_steps_and_rejects_historical_receipt(self):
        workflow = self.work / 'workflow.yml'
        workflow.write_text('jobs:\n  test:\n    steps:\n      - name: New AL2 test\n        run: echo AL2\n'
                            '      - name: New NR test\n        run: echo NR\n'
                            '      - name: New FG test\n        run: echo FG\n')
        steps = []
        for n, name in enumerate(('AL2', 'NR', 'FG'), 1):
            script, log = f'{n:02}.sh', f'{n:02}.log'
            put(self.work / script, ('echo ' + name).encode())
            put(self.work / log, (name + '\n').encode())
            steps.append(dict(name='New ' + name + ' test', exit=0, script=script, log=log,
                              script_sha256=self.b.sha(self.work / script), log_sha256=self.b.sha(self.work / log)))
        report = dict(schema=1, version='2.3.6', passed=True, source_commit='a' * 40,
                      source_unchanged=True, fixture=False, source_manifest_sha256='b' * 64,
                      source_manifest_sha256_after='b' * 64, workflow_sha256=self.b.sha(workflow), steps=steps)
        self.b.validate_cpu_report(report, 'a' * 40, self.work, expected_source_digest='b' * 64, workflow=workflow)
        for delta in (dict(version='2.3.1'), dict(source_commit=self.b.baseline.REVISION),
                      dict(steps=steps[:-1]), dict(source_manifest_sha256_after='c' * 64)):
            with self.subTest(delta=delta), self.assertRaises(RuntimeError):
                self.b.validate_cpu_report(dict(report, **delta), 'a' * 40, self.work,
                                           expected_source_digest='b' * 64, workflow=workflow)

    def test_release_docs_must_exist_in_the_validated_source_snapshot(self):
        repo = self.work / 'repo'; tree = self.work / 'tree'
        snapshot = dict(files={})
        with self.assertRaisesRegex(RuntimeError, 'release document'):
            self.b.stage_release_docs(tree, snapshot, repo=repo)
        for name in set(self.b.DOCUMENTS.values()):
            relative = 'docs/releases/2.3.6/' + name
            put(repo / relative, ('Reviewed ' + name).encode())
            snapshot['files'][relative] = self.b.sha(repo / relative)
        self.b.stage_release_docs(tree, snapshot, repo=repo)
        for target, source in self.b.DOCUMENTS.items():
            self.assertEqual((tree / target).read_bytes(), (repo / 'docs/releases/2.3.6' / source).read_bytes())
        source = repo / 'docs/releases/2.3.6' / next(iter(self.b.DOCUMENTS.values()))
        source.write_bytes(b'changed after freeze')
        with self.assertRaisesRegex(RuntimeError, 'release document'):
            self.b.stage_release_docs(self.work / 'another-tree', snapshot, repo=repo)

    def test_proxy_layout_derivation_rejects_extra_edits_and_stale_pins(self):
        history, tree = self.work / 'history', self.work / 'tree'
        old = {kind: dict(sha256=str(index + 1) * 64) for index, kind in enumerate(self.b.legacy.PROXIES)}
        new = {kind: dict(sha256=str(index + 4) * 64) for index, kind in enumerate(self.b.legacy.PROXIES)}
        before = b'fixed installer policy\n' + b'\n'.join(
            (f"'{kind}.dll'='" + old[kind]['sha256'] + "'").encode() for kind in self.b.legacy.PROXIES)
        path = 'installer/h024/layout.ps1'
        put(history / path, before); put(tree / path, before)
        base_files = {self.b.ROUTES[kind]: row for kind, row in old.items()}
        files = {self.b.ROUTES[kind]: row for kind, row in new.items()}
        with self.assertRaisesRegex(RuntimeError, 'layout derivation'):
            self.b.verify_layout_derivation(history, tree, base_files, files)
        data = before
        for kind in self.b.legacy.PROXIES:
            data = data.replace(old[kind]['sha256'].encode(), new[kind]['sha256'].encode())
        put(tree / path, data)
        self.b.verify_layout_derivation(history, tree, base_files, files)
        put(tree / path, data + b'\nextra unmanaged change')
        with self.assertRaisesRegex(RuntimeError, 'layout derivation'):
            self.b.verify_layout_derivation(history, tree, base_files, files)

    def test_host_build_gate_rejects_mixed_revision_fixture_and_wrong_machine(self):
        fixture = load('release236_pe_fixture', HERE.parent / 'v164/test_builder.py')
        binary = self.work / 'OptiScalerDx9Host.exe'
        binary.write_bytes(fixture.pe(0x8664, False))
        sources = {'host.cpp': '1' * 64, 'wire.h': '2' * 64}
        report = dict(passed=True, source_revision='a' * 40, sha256=self.b.sha(binary), bytes=binary.stat().st_size,
                      source_matches_revision=True, source_unchanged=True,
                      source_sha256=sources, source_sha256_after=sources)
        self.b.validate_binary(binary, report, 'a' * 40, 'host', sources)
        for delta in (dict(source_revision='b' * 40), dict(fixture=True), dict(passed=False),
                      dict(source_sha256_after={}), dict(sha256='0' * 64)):
            with self.subTest(delta=delta), self.assertRaises(RuntimeError):
                self.b.validate_binary(binary, dict(report, **delta), 'a' * 40, 'host', sources)
        binary.write_bytes(fixture.pe(0x14c, False))
        report.update(sha256=self.b.sha(binary), bytes=binary.stat().st_size)
        with self.assertRaisesRegex(RuntimeError, 'architecture'):
            self.b.validate_binary(binary, report, 'a' * 40, 'host', sources)


class InstallerContracts(unittest.TestCase):
    def setUp(self):
        self.i = load('release236_install_test', HERE / 'test_install.py')
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def test_231_upgrade_requires_new_core_and_preserves_whole_vendor_set(self):
        package, base = self.work / 'package', self.work / 'base'
        lock = dict(artifact=dict(version='V.B20'), files=[], notices=[])
        for group, count in (('files', 30), ('notices', 2)):
            for n in range(count):
                data = f'{group}:{n}'.encode(); path = f'anr/{group}/{n}.dat'
                lock[group].append(dict(destination=path, bytes=len(data), sha256=digest(data)))
                for root in (package, base):
                    put(root / 'bundled' / path, data)
        for root in (package, base):
            put(root / 'opennr/OptiScaler.dll', b'old core')
        with patch.object(self.i.builder, 'verify_base') as gate:
            with self.assertRaisesRegex(RuntimeError, 'newly built core'):
                self.i.verify_upgrade231(package, base, lock)
            put(package / 'opennr/OptiScaler.dll', b'new actual core placeholder for this unit test')
            record = self.i.verify_upgrade231(package, base, lock)
            gate.assert_called_with(base)
            self.assertEqual(record['baseline_source_revision'], self.i.builder.baseline.REVISION)
            self.assertEqual(record['files'], 32)
            self.assertTrue(record['core_changed'])
            put(package / 'bundled/anr/notices/0.dat', b'changed notice')
            with self.assertRaisesRegex(RuntimeError, 'ANR B20 file'):
                self.i.verify_upgrade231(package, base, lock)


if __name__ == '__main__':
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Actual item validation, metadata, documentation and assemble-manifest scope.

The assemble fixture replaces only external source/build/seal/installer gates.
It executes validate_items, refresh_metadata, documentation and assemble itself;
it is not product build, release acceptance, or sealed-package evidence.
"""
from __future__ import annotations

from contextlib import ExitStack
import copy
import importlib.util
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('v113_item_scope_release', HERE / 'release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
ev = release.ev


class ItemAcceptanceScopeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='v113-item-scope-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.snapshot = {'revision': 'a' * 40, 'files': {}}
        self.tree = 'b' * 40
        evidence = self.root / 'actual-fixture.log'
        evidence.write_text('Metadata fixture only; no product acceptance claim.\n')
        self.ref = {'path': evidence.name, 'sha256': ev.sha(evidence)}
        self.report = {
            'schema': 1, 'fixture': True, 'passed': True, 'source_unchanged': True,
            'source_revision': self.snapshot['revision'], 'source_tree': self.tree,
            'items': [dict(id='B' + str(number), status='applied', acceptance_scope='full',
                           limitations=[], why='Fixture ölçütleri tam karşılandı.',
                           summary_tr='Fixture madde ' + str(number), acceptance_attempts=1,
                           decision_commit=self.snapshot['revision'], evidence=[copy.deepcopy(self.ref)])
                      for number in range(1, 8)],
            'final_commands': [dict(item='B' + str(number), source_revision=self.snapshot['revision'],
                                    source_tree=self.tree, exit_code=0,
                                    command=['fixture-metadata-record'], started_utc='fixture-start',
                                    finished_utc='fixture-end', log=self.ref['path'],
                                    log_sha256=self.ref['sha256']) for number in range(1, 8)],
        }
        self.path = self.root / 'items.json'

    def validate(self):
        ev.write(self.path, self.report)
        return ev.validate_items(self.path, self.snapshot, self.tree)

    def partial(self, name):
        row = self.report['items'][int(name[1:]) - 1]
        row.update(acceptance_scope='partial', why=name + ' tam kabul ölçütü karşılanmadı (fixture).',
                   limitations=[name + ' kalan sınır (fixture).'])

    def rollback(self, name):
        self.partial(name)
        row = self.report['items'][int(name[1:]) - 1]
        proof = self.root / (name + '-rollback.json')
        ev.write(proof, {'fixture': True, 'passed': True, 'revert_verified': True})
        row.update(status='rolled_back', acceptance_attempts=2,
                   rollback={'path': proof.name, 'sha256': ev.sha(proof)})
        self.report['final_commands'] = [entry for entry in self.report['final_commands'] if entry['item'] != name]

    def assemble_fixture(self):
        """Keep the production item-to-manifest path; substitute only external gates."""
        repo = self.root / 'fixture-repo'
        repo.mkdir()
        def git(*args):
            return subprocess.check_output(['git', '-C', str(repo), *args], text=True,
                                           stderr=subprocess.DEVNULL).strip()
        git('init', '-q')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-q', '--allow-empty', '-m', 'Metadata fixture only')
        revision, self.tree = git('rev-parse', 'HEAD'), git('rev-parse', 'HEAD^{tree}')
        self.snapshot['revision'] = self.report['source_revision'] = revision
        self.report['source_tree'] = self.tree
        for item in self.report['items']:
            item['decision_commit'] = revision
        for command in self.report['final_commands']:
            command.update(source_revision=revision, source_tree=self.tree)
        ev.write(self.path, self.report)
        base, builds = self.root / 'fixture-base', self.root / 'fixture-builds'
        base.mkdir(); builds.mkdir()
        def put(root, name, data):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return path
        def identity(path):
            return dict(bytes=path.stat().st_size, sha256=ev.sha(path),
                        architecture='fixture-data', exports_sha256='fixture-no-PE')
        identities, binaries, reports = {}, {}, {}
        for role, paths in ev.ROLE_PATHS.items():
            binary = put(builds, ev.BUILD_FILES[role], ('fixture-' + role).encode())
            binaries[role] = binary
            reports[role] = {'fixture': True, 'role': role}
            for name in paths:
                put(base, name, b'baseline-fixture')
                identities[name] = identity(binary)
        for role in ev.SCRIPTS:
            ev.write((builds / ev.BUILD_FILES[role]).parent / 'build-result.json', reports[role])
        bridges = [{'source': ev.ROLE_PATHS[role][0], 'path': role} for role in ('host', 'dxgi', 'd3d9', 'opengl32')]
        ev.write(base / 'BUILD-INFO.json', {
            'installer_user_preservation': {},
            'x86_transport': [{'path': row['source']} for row in bridges],
        })
        (base / 'installer').mkdir(exist_ok=True)
        ev.write(base / 'installer/components.json', {'components': [
            {'id': 'mochi', 'files': []}, {'id': 'bridges', 'files': bridges}]})
        put(base, 'TEST-SONUCLARI.json', b'{}\n')
        put(base, 'installer/h024/transaction.ps1', b'# fixture only\n')
        put(base, release.CARRIER_SIDECAR, b'baseline-fixture\n')
        put(base, 'KULLANIM.md', b'Historical fixture usage\n')
        old = {path.relative_to(base).as_posix(): identity(path) for path in base.rglob('*') if path.is_file()}
        cpu = self.root / 'fixture-cpu.json'; ev.write(cpu, {'fixture': True})
        args = SimpleNamespace(base=base, repo=repo, revision=revision, builds=builds, cpu=cpu,
                               items=self.path, out=self.root / 'fixture-package',
                               evidence_out=self.root / 'fixture-evidence')
        seal = SimpleNamespace(seal=lambda stage, manifest: ev.write(stage / release.MANIFEST, manifest))
        with ExitStack() as stack:
            stack.enter_context(patch.object(ev, 'frozen_source', return_value=(self.snapshot, self.tree)))
            stack.enter_context(patch.object(release, 'verify_base', return_value=({'fixture': True}, old)))
            stack.enter_context(patch.object(release, 'helpers', return_value=(seal, SimpleNamespace(file_identity=identity))))
            stack.enter_context(patch.object(ev, 'validate_cpu', return_value=({'fixture': True}, {})))
            stack.enter_context(patch.object(ev, 'validate_builds', return_value=(identities, reports, binaries, {})))
            stack.enter_context(patch.object(release.installer, 'apply', return_value={'fixture': True}))
            stack.enter_context(patch.object(release, 'verify_package', return_value=({'fixture': True}, {}, {})))
            release.assemble(args)
        return args.out

    def assert_published_scope(self, package, expected_status, partial_items):
        for name, key in [('BUILD-INFO.json', 'release_scope'),
                          ('installer/h024/payload.json', 'release_scope'),
                          ('installer/components.json', 'release_scope'),
                          (release.MANIFEST, 'release_scope'), ('TEST-SONUCLARI.json', None),
                          ('installer/release113-evidence.json', 'gate')]:
            with self.subTest(file=name):
                data = ev.read(package / name)
                scope = data[key] if key else data
                self.assertEqual(scope.get('status'), expected_status)
                self.assertEqual(scope.get('partial_items'), partial_items)
                for item in self.report['items']:
                    expected = {field: item[field] for field in ('status', 'acceptance_scope', 'limitations', 'why')}
                    self.assertEqual(scope.get('item_acceptance', {}).get(item['id']), expected)

    def test_applied_partial_b1_b3_is_partial_without_any_rollback(self):
        self.partial('B1'); self.partial('B3')
        _, _, scope = self.validate()
        self.assertEqual(scope['status'], 'PARTIAL')
        self.assertEqual(scope.get('partial_items'), ['B1', 'B3'])
        self.assertEqual(scope['applied_items'], ['B' + str(i) for i in range(1, 8)])
        self.assertEqual(scope['rolled_back_items'], [])

    def test_actual_assemble_keeps_partial_scope_in_all_metadata_and_manifest(self):
        self.partial('B1'); self.partial('B3')
        package = self.assemble_fixture()
        self.assert_published_scope(package, 'PARTIAL', ['B1', 'B3'])

    def test_actual_documentation_explains_partial_and_rolled_back_items(self):
        self.partial('B1'); self.partial('B3'); self.rollback('B4')
        package = self.assemble_fixture()
        self.assert_published_scope(package, 'PARTIAL', ['B1', 'B3', 'B4'])
        text = (package / '1.1.3-OKU.md').read_text()
        self.assertIn('| B1 | Uygulandı | Kısmi |', text)
        self.assertIn('| B3 | Uygulandı | Kısmi |', text)
        self.assertIn('| B4 | Geri alındı | Kısmi |', text)
        for item in self.report['items']:
            self.assertIn(item['why'], text)
            for limitation in item['limitations']:
                self.assertIn(limitation, text)
        self.assertNotIn('`NrPresentWaitCapMs=100`', text)
        self.assertNotIn('NrPresentWaitCapMs', ev.read(package / 'BUILD-INFO.json')['new_ini_defaults']['DlssNr'])
        self.assertEqual((package / 'OKU-BENI.md').read_text(), text)

    def test_fully_accepted_items_keep_applied_aggregate(self):
        _, _, scope = self.validate()
        self.assertEqual(scope['status'], 'APPLIED')
        self.assertEqual(scope.get('partial_items'), [])

    def test_rollback_stays_a_terminal_rollback_and_partial_acceptance(self):
        self.rollback('B4')
        _, _, scope = self.validate()
        self.assertEqual(scope['status'], 'PARTIAL')
        self.assertEqual(scope['rolled_back_items'], ['B4'])
        self.assertNotIn('B4', scope['applied_items'])
        self.assertEqual(scope.get('partial_items'), ['B4'])

    def test_missing_acceptance_scope_is_rejected(self):
        del self.report['items'][0]['acceptance_scope']
        with self.assertRaisesRegex(RuntimeError, 'scope'):
            self.validate()

    def test_unknown_acceptance_scope_is_rejected(self):
        self.report['items'][0]['acceptance_scope'] = 'pending'
        with self.assertRaisesRegex(RuntimeError, 'scope'):
            self.validate()

    def test_partial_acceptance_requires_limitations(self):
        self.partial('B1'); self.report['items'][0]['limitations'] = []
        with self.assertRaisesRegex(RuntimeError, 'limitation'):
            self.validate()

    def test_limitations_must_be_an_explicit_list_of_nonempty_strings(self):
        for value in (None, 'a boundary', [''], ['   '], [False]):
            with self.subTest(value=value):
                self.partial('B1'); self.report['items'][0]['limitations'] = value
                with self.assertRaisesRegex(RuntimeError, 'limitation'):
                    self.validate()

    def test_limitations_field_is_required_even_for_full_acceptance(self):
        del self.report['items'][0]['limitations']
        with self.assertRaisesRegex(RuntimeError, 'limitation'):
            self.validate()

    def test_why_is_required_for_full_and_partial_acceptance(self):
        for scope in ('full', 'partial'):
            for value in (None, '', '   '):
                with self.subTest(scope=scope, value=value):
                    self.report['items'][0].update(acceptance_scope=scope, why=value,
                                                   limitations=[] if scope == 'full' else ['Boundary'])
                    with self.assertRaisesRegex(RuntimeError, 'why'):
                        self.validate()

    def test_full_acceptance_with_limitations_is_inconsistent(self):
        self.report['items'][0]['limitations'] = ['A requested criterion is unmet.']
        with self.assertRaisesRegex(RuntimeError, 'scope|limitation'):
            self.validate()

    def test_rolled_back_cannot_claim_full_acceptance(self):
        self.rollback('B4')
        self.report['items'][3].update(acceptance_scope='full', limitations=[])
        with self.assertRaisesRegex(RuntimeError, 'scope|rolled.back|acceptance'):
            self.validate()

    def test_terminal_status_vocabulary_is_unchanged(self):
        self.report['items'][0]['status'] = 'partial'
        with self.assertRaisesRegex(RuntimeError, 'terminal'):
            self.validate()

    def test_partial_acceptance_still_requires_final_source_command(self):
        self.partial('B1')
        self.report['final_commands'] = self.report['final_commands'][1:]
        with self.assertRaisesRegex(RuntimeError, 'final-source'):
            self.validate()

    def test_partial_acceptance_does_not_bypass_evidence_hash(self):
        self.partial('B1'); self.report['items'][0]['evidence'][0]['sha256'] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, 'hash'):
            self.validate()

    def test_rollback_still_requires_verified_revert(self):
        self.rollback('B4')
        proof = self.root / 'B4-rollback.json'
        ev.write(proof, {'fixture': True, 'passed': True, 'revert_verified': False})
        self.report['items'][3]['rollback']['sha256'] = ev.sha(proof)
        with self.assertRaisesRegex(RuntimeError, 'revert'):
            self.validate()

    def test_partial_acceptance_does_not_allow_third_attempt(self):
        self.partial('B1'); self.report['items'][0]['acceptance_attempts'] = 3
        with self.assertRaisesRegex(RuntimeError, 'two'):
            self.validate()


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Real archive and immutable-payload guard tests, without building a product."""
import importlib.util
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('v115_release_tests', HERE / 'release.py')
release = importlib.util.module_from_spec(spec); spec.loader.exec_module(release)


class DeliveryGuards(unittest.TestCase):
    def installer_report(self, root):
        ids = [kind + '-' + arch + '-' + profile
               for kind in ('fresh', 'upgrade112', 'upgrade113', 'upgrade114')
               for arch in ('x86', 'x64') for profile in ('auto', 'legacy', 'modern')]
        commands = []
        for name in ids:
            profile = name.rsplit('-', 1)[1]
            if name.startswith('fresh-'):
                rows = [('01-candidate-install', 'install', profile, '1.1.5'),
                        ('02-candidate-uninstall', 'uninstall', 'auto', '1.1.5')]
            else:
                version = {'upgrade112': '1.1.2', 'upgrade113': '1.1.3', 'upgrade114': '1.1.4'}[name.split('-')[0]]
                rows = [('01-baseline-install', 'install', 'auto', version),
                        ('02-candidate-upgrade', 'install', profile, '1.1.5'),
                        ('03-candidate-auto-reinstall', 'install', 'auto', '1.1.5'),
                        ('04-rollback-to-' + version.replace('.', ''), 'rollback', 'auto', '1.1.5'),
                        ('05-baseline-uninstall', 'uninstall', 'auto', version)]
            for label, action, selected, version in rows:
                log = root / name / (label + '.log')
                log.parent.mkdir(exist_ok=True)
                log.write_text('Validator fixture only: ' + name + ' / ' + label + '\n')
                commands.append(dict(case=name, name=label, action=action, profile=selected,
                    package_revision='a' * 40 if version == '1.1.5' else release.UPGRADE_REVISIONS[version],
                    package_critical_sha256='c' * 64 if version == '1.1.5' else release.UPGRADE_CRITICAL[version],
                    complete=True, exit_code=0, log=log.relative_to(root).as_posix(),
                    log_sha256=hashlib.sha256(log.read_bytes()).hexdigest()))
        return dict(passed=True, input_immutable=True, version='1.1.5', candidate_revision='a' * 40,
                    candidate_critical_sha256='c' * 64, powershell_executed=True, windows_executed=False,
                    baseline_versions=['1.1.2', '1.1.3', '1.1.4'], baseline_critical_sha256={
                        '1.1.2': '223b99991a7a0bfbd647474b05da7feb8b8df3ca407a4eb82367c874316e6412',
                        '1.1.3': '8f297768d0da02dbb3189ee6dd71564b13f64de893c4c60db1284258a95fedb3',
                        '1.1.4': 'b78145c0ed83a6cc336c9ad039cc15bd82c4ac15355f92b40630f795fec35cea'},
                    baseline_revisions=release.UPGRADE_REVISIONS,
                    expected_cases=ids, cases=[dict(name=name, passed=True, **(
                        {} if name.startswith('fresh-') else dict(
                            baseline_version={'upgrade112': '1.1.2', 'upgrade113': '1.1.3', 'upgrade114': '1.1.4'}[name.split('-')[0]],
                            baseline_revision=release.UPGRADE_REVISIONS[
                                {'upgrade112': '1.1.2', 'upgrade113': '1.1.3', 'upgrade114': '1.1.4'}[name.split('-')[0]]],
                            exact_baseline_rollback_verified=True))) for name in ids],
                    expected_transactions=102,
                    commands=commands)

    def test_complete_three_baseline_matrix_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = self.installer_report(root)
            self.assertEqual(release.validate_install_matrix(
                report, root, {'critical_sha256': 'c' * 64}, 'a' * 40), (24, 102))
            for mutation in ('old_matrix', 'missing_baseline', 'bad_baseline_pin', 'bad_baseline_revision',
                             'unverified_rollback', 'failed_transaction', 'bad_log', 'duplicate_transaction',
                             'reused_log', 'wrong_package', 'wrong_package_seal', 'wrong_action', 'wrong_profile'):
                broken = copy.deepcopy(report)
                if mutation == 'old_matrix':
                    broken['cases'] = broken['cases'][:12]
                    broken['expected_cases'] = broken['expected_cases'][:12]
                    broken['commands'] = broken['commands'][:42]
                    broken['expected_transactions'] = 42
                elif mutation == 'missing_baseline':
                    broken['baseline_versions'] = ['1.1.2']
                elif mutation == 'bad_baseline_pin':
                    broken['baseline_critical_sha256']['1.1.3'] = '0' * 64
                elif mutation == 'bad_baseline_revision':
                    broken['baseline_revisions']['1.1.3'] = '0' * 40
                elif mutation == 'unverified_rollback':
                    broken['cases'][12]['exact_baseline_rollback_verified'] = False
                elif mutation == 'failed_transaction':
                    broken['commands'][1]['exit_code'] = 1
                elif mutation == 'bad_log':
                    broken['commands'][1]['log_sha256'] = '0' * 64
                elif mutation == 'duplicate_transaction':
                    broken['commands'][1] = copy.deepcopy(broken['commands'][0])
                elif mutation == 'reused_log':
                    broken['commands'][1]['log'] = broken['commands'][0]['log']
                    broken['commands'][1]['log_sha256'] = broken['commands'][0]['log_sha256']
                elif mutation == 'wrong_package':
                    broken['commands'][12]['package_revision'] = 'a' * 40
                elif mutation == 'wrong_package_seal':
                    broken['commands'][12]['package_critical_sha256'] = 'c' * 64
                elif mutation == 'wrong_action':
                    broken['commands'][1]['action'] = 'install'
                else:
                    broken['commands'][3]['profile'] = 'modern'
                with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                    release.validate_install_matrix(broken, root, {'critical_sha256': 'c' * 64}, 'a' * 40)

    def test_current_package_preserves_previous_release_evidence(self):
        self.assertNotIn('installer/release114-evidence.json', release.CHANGED)
        self.assertNotIn('1.1.4-OKU.md', release.CHANGED)
        self.assertEqual(release.ADDED, {'1.1.5-OKU.md', 'installer/release115-evidence.json'})
        self.assertEqual(release.installer.defaults(True), {
            'DlssNr': {'NrPresentWaitCapMs': '100', 'NrChromaFidelity': '0',
                       'F5AutoFfxPercent': '0', 'GlFgInputWaitMs': '0'},
            'Menu': {'LemmylevniStatusLine': 'false'}, 'DxgiX86': {'SharedFence': 'false'}})

    def test_model_and_historical_probe_changes_fail_preservation(self):
        old = {'model.bin': {'bytes': 1, 'sha256': 'a'},
               'opennr/dlssnr-amd/nr_present_probe.exe': {'bytes': 1, 'sha256': 'b'}}
        for target in old:
            new = {**old, **{name: {'bytes': 1, 'sha256': 'c'} for name in release.ADDED}}
            new[target] = {'bytes': 1, 'sha256': 'changed'}
            with self.subTest(target=target):
                with self.assertRaisesRegex(RuntimeError, 'Protected'):
                    release.preservation(old, new)

    def test_no_baseline_file_may_disappear(self):
        with self.assertRaisesRegex(RuntimeError, 'removed'):
            release.preservation({'old.txt': {}}, {})

    def test_zip_reads_back_real_bytes_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); path = root / 'run.sh'; path.write_bytes(b'#!/bin/sh\nexit 0\n'); path.chmod(0o755)
            result = release.zip_write(root / 'delivery.zip', {'source/run.sh': path, 'source/identity.txt': b'abc\n'})
            self.assertTrue(result['all_members_read_back'])
            self.assertEqual(result['files'], 2)
            with zipfile.ZipFile(root / 'delivery.zip') as archive:
                self.assertEqual(archive.read('source/run.sh'), b'#!/bin/sh\nexit 0\n')
                self.assertEqual(archive.getinfo('source/run.sh').external_attr >> 16, 0o100755)

    def test_case_colliding_zip_paths_fail_before_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.zip'
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                release.zip_write(path, {'Root/File.txt': b'a', 'root/file.txt': b'b'})
            self.assertFalse(path.exists())


if __name__ == '__main__':
    unittest.main()

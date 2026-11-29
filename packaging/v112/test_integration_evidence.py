"""Synthetic unit fixtures for the archive gate; no installer is executed here."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import integration_evidence as gate


class IntegrationEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.seal = dict(release_build='1.1.2-main', source_revision='unit-revision',
                         critical_sha256='unit-critical', manifest_sha256='unit-manifest', files=7)
        self.snapshot = dict(revision='unit-revision', files={gate.RUNNER: 'unit-runner'})
        self.files = {'results.json': {'sha256': 'unit-report'}}
        self.receipts = {}
        self.report = dict(schema=1, powershell_version='7.4.6', pwsh_sha256=gate.PWSH_SHA256,
                           version='1.1.2', passed=True, input_immutable=True,
                           all_runtime_payloads_match_repaired_carrier=True, powershell_executed=True,
                           powershell_execution_attempted=True, windows_executed=False, physical_gpu_executed=False,
                           game_executed=False, real_host_executed=False, model_tools_executed=False,
                           baseline_revision=gate.BASE_REVISION, baseline_critical_sha256=gate.BASE_CRITICAL,
                           candidate_revision='unit-revision', candidate_critical_sha256='unit-critical',
                           candidate_validation=dict(self.seal, passed=True, version='1.1.2'),
                           test_source_revision='unit-revision', fixture_source_sha256='unit-runner',
                           expected_cases=list(gate.CASES), expected_transactions=14, cases=[], commands=[])
        for name, (profile, steps) in gate.CASES.items():
            self.report['cases'].append(dict(name=name, passed=True, selected_profile=profile,
                                             selected_pacing=2 if profile == 'modern' else 0))
            for step, package, action, selected in steps:
                prefix = name + '/' + step
                body = ('unit log ' + prefix).encode()
                digest = sha256(body).hexdigest()
                self.files[prefix + '.log'] = dict(bytes=len(body), sha256=digest)
                base = package == 'base'
                command = dict(case=name, name=step, action=action, profile=profile if selected else 'auto',
                               complete=True, exit_code=0, log=prefix+'.log', log_sha256=digest,
                               installer_sha256=gate.BASE_INSTALLER if base else 'unit-installer',
                               package_revision=gate.BASE_REVISION if base else 'unit-revision',
                               package_critical_sha256=gate.BASE_CRITICAL if base else 'unit-critical')
                self.report['commands'].append(command)
                self.receipts[prefix+'-command.json'] = dict(command)

    def verify(self):
        return gate.verify(self.report, self.seal, self.snapshot, 'unit-installer', self.files, self.receipts.__getitem__)

    def test_complete_fixture(self):
        self.assertEqual(self.verify()['transactions'], 14)

    def test_wrong_schema_or_powershell_identity(self):
        for key, value in (('schema', 2), ('powershell_version', '7.4.5'), ('pwsh_sha256', '0' * 64)):
            with self.subTest(key=key):
                original = self.report[key]
                self.report[key] = value
                with self.assertRaises(ValueError):
                    self.verify()
                self.report[key] = original

    def test_missing_result_field(self):
        del self.report['game_executed']
        with self.assertRaises(ValueError):
            self.verify()

    def test_failed_command(self):
        self.report['commands'][-1]['exit_code'] = 1
        with self.assertRaises(ValueError):
            self.verify()

    def test_partial_run(self):
        self.report['commands'].pop()
        with self.assertRaises(ValueError):
            self.verify()

    def test_duplicate_case(self):
        self.report['cases'][-1] = self.report['cases'][0]
        with self.assertRaises(ValueError):
            self.verify()

    def test_stale_runner(self):
        self.report['fixture_source_sha256'] = 'another-runner'
        with self.assertRaises(ValueError):
            self.verify()

    def test_different_sealed_package(self):
        self.seal['critical_sha256'] = 'another-package'
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_installer_in_transaction(self):
        self.report['commands'][0]['installer_sha256'] = gate.BASE_INSTALLER
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_log(self):
        del self.files[self.report['commands'][0]['log']]
        with self.assertRaises(ValueError):
            self.verify()

    def test_altered_log(self):
        self.files[self.report['commands'][0]['log']]['sha256'] = 'changed'
        with self.assertRaises(ValueError):
            self.verify()

    def test_individual_receipt_disagrees(self):
        next(iter(self.receipts.values()))['complete'] = False
        with self.assertRaises(ValueError):
            self.verify()


if __name__ == '__main__':
    unittest.main()

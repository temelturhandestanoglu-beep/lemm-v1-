"""Bind the final archive to the completed four-case installer run."""

BASE_REVISION = 'd5368aa0348ffbf58882fddabf343a7df85720dd'
BASE_CRITICAL = 'f7d8ae6cc81204e227201fd7222d6f91af5c0c08cf38afc105a267ee2b4d73df'
BASE_INSTALLER = '8bd96e5ab3d57d44e4a9cf70d59e23232715c5b7d59aa1f9021d07b10bd7ce04'
PWSH_SHA256 = '827b5d8ed210a85bf06214e500a955f5ad72bd0afd90127de727eb7d5d70187e'
RUNNER = 'packaging/v112/test_install.py'
FRESH = (
    ('01-candidate-install', 'candidate', 'install', True),
    ('02-candidate-uninstall', 'candidate', 'uninstall', False),
)
UPGRADE = (
    ('01-baseline-install', 'base', 'install', False),
    ('02-candidate-upgrade', 'candidate', 'install', True),
    ('03-candidate-auto-reinstall', 'candidate', 'install', False),
    ('04-rollback-to-carrier', 'candidate', 'rollback', False),
    ('05-baseline-uninstall', 'base', 'uninstall', False),
)
CASES = {'fresh-x86-legacy': ('legacy', FRESH), 'fresh-x64-modern': ('modern', FRESH),
         'daniel-x86-legacy-upgrade': ('legacy', UPGRADE), 'daniel-x64-modern-upgrade': ('modern', UPGRADE)}


def require(condition, message):
    if not condition:
        raise ValueError('Installer evidence: ' + message)


def verify(report, seal, snapshot, installer_sha, validation_files, read_validation):
    require(type(report.get('schema')) is int and report['schema'] == 1, 'wrong report schema')
    require(report.get('powershell_version') == '7.4.6' and report.get('pwsh_sha256') == PWSH_SHA256,
            'wrong PowerShell version or executable')
    revision = seal['source_revision']
    require(seal['release_build'] == '1.1.2-main' and report.get('version') == '1.1.2', 'wrong release')
    require(snapshot['revision'] == report.get('candidate_revision') == report.get('test_source_revision')
            == revision and report.get('fixture_source_sha256') == snapshot['files'][RUNNER], 'stale source')
    require(report.get('candidate_critical_sha256') == seal['critical_sha256']
            and report.get('baseline_revision') == BASE_REVISION
            and report.get('baseline_critical_sha256') == BASE_CRITICAL, 'wrong package')
    candidate = report['candidate_validation']
    for key in ('critical_sha256', 'manifest_sha256', 'source_revision', 'files'):
        require(candidate.get(key) == seal[key], 'candidate validation differs: ' + key)
    require(candidate.get('passed') is True and candidate.get('version') == '1.1.2', 'candidate did not pass')
    for key in ('passed', 'input_immutable', 'all_runtime_payloads_match_repaired_carrier',
                'powershell_executed', 'powershell_execution_attempted'):
        require(report.get(key) is True, key)
    for key in ('windows_executed', 'physical_gpu_executed', 'game_executed', 'real_host_executed',
                'model_tools_executed'):
        require(report.get(key) is False, key)
    require(sorted(report['expected_cases']) == sorted(CASES)
            and sorted(row['name'] for row in report['cases']) == sorted(CASES), 'missing or duplicate case')
    require(report['expected_transactions'] == len(report['commands']) == 14, 'expected fourteen transactions')
    identities = {'base': (BASE_REVISION, BASE_CRITICAL, BASE_INSTALLER),
                  'candidate': (revision, seal['critical_sha256'], installer_sha)}
    for case in report['cases']:
        name = case['name']
        profile, steps = CASES[name]
        require(case['passed'] is True and case['selected_profile'] == profile
                and case['selected_pacing'] == (2 if profile == 'modern' else 0), 'wrong result: ' + name)
        rows = [row for row in report['commands'] if row['case'] == name]
        require([row['name'] for row in rows] == [step[0] for step in steps], 'wrong steps: ' + name)
        for row, (step, package, action, selected) in zip(rows, steps):
            require(row['complete'] is True and type(row['exit_code']) is int and row['exit_code'] == 0
                    and row['action'] == action and row['profile'] == (profile if selected else 'auto'),
                    'unsuccessful or incorrect command: ' + step)
            require(tuple(row[key] for key in ('package_revision', 'package_critical_sha256', 'installer_sha256'))
                    == identities[package], 'wrong transaction input: ' + step)
            prefix = name + '/' + step
            log = prefix + '.log'
            require(row['log'] == log and log in validation_files and validation_files[log]['bytes'] > 0
                    and row['log_sha256'] == validation_files[log]['sha256'], 'missing or altered log: ' + log)
            require(read_validation(prefix + '-command.json') == row, 'command receipt differs: ' + step)
    return {'results_sha256': validation_files['results.json']['sha256'], 'cases': 4, 'transactions': 14,
            'runner_sha256': snapshot['files'][RUNNER], 'candidate_critical_sha256': seal['critical_sha256']}

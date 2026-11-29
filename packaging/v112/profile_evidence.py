"""Bind profile evidence to the frozen release inputs and retained command logs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
SOURCE_FILES = frozenset((
    'packaging/h024/overlay/installer/h024/transaction.ps1',
    'packaging/h024/overlay/installer/h024/install.ps1',
    'packaging/h024/overlay/installer/tr-TR.json',
    'packaging/v112/pacing.py',
    'tests/test_installer_pacing112.py',
    'tests/installer_pacing112.ps1',
))
IDS_PATH = 'packaging/v112/profile_case_ids.json'
BASE_TRANSACTION = '1cc2b4423864d39eed18dd0afe9d4610f5af62caab0ae72d35d24c85e00af358'
PWSH_SHA = '827b5d8ed210a85bf06214e500a955f5ad72bd0afd90127de727eb7d5d70187e'
COMMANDS = {
    **{'test_actual_cli_selects_preserves_and_recovers_profile/' + name + '.log': 0
       for name in ('fresh', 'select-modern', 'keep-modern', 'recover-legacy', 'parameter-positions')},
    'test_actual_cli_selects_preserves_and_recovers_profile/invalid.log': 1,
    'test_packaged_profiles_and_surgical_idempotent_overlay/matrix.log': 0,
    'test_source_profile_matrix/matrix.log': 0,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_log(root, name, digest):
    require(isinstance(name, str) and bool(name), 'Profile log name missing')
    relative = PurePosixPath(name)
    require(not relative.is_absolute() and '..' not in relative.parts and '\\' not in name
            and relative.as_posix() == name, 'Unsafe profile log path')
    path = root / name
    require(path.is_file() and not path.is_symlink()
            and path.resolve().is_relative_to(root.resolve()), 'Profile log missing: ' + name)
    require(all(not parent.is_symlink() for parent in path.parents if parent != root.parent),
            'Profile log uses a symlink')
    require(sha(path) == digest, 'Profile log hash differs: ' + name)
    return name


def validate(report, snapshot, log_root: Path):
    """Return safe log names only after every current profile proof gate passes."""
    require(report.get('schema') == 1 and report.get('passed') is True,
            'Passing profile evidence required')
    require(report.get('source_revision') == snapshot.get('revision'), 'Stale profile source revision')
    source_hashes = report.get('source_sha256', {})
    require(set(source_hashes) == SOURCE_FILES, 'Profile source evidence is incomplete')
    require(all(source_hashes[name] == snapshot.get('files', {}).get(name) for name in SOURCE_FILES),
            'Profile test inputs differ from the committed release')
    ids_path = HERE / 'profile_case_ids.json'
    require(sha(ids_path) == snapshot.get('files', {}).get(IDS_PATH),
            'Expected profile case inventory differs from the committed release')
    expected_groups = json.loads(ids_path.read_text(encoding='utf-8'))
    expected = [name for group in expected_groups.values() for name in group]
    cases = report.get('cases', [])
    names = [case.get('name') for case in cases]
    require(len(expected) == len(set(expected)) == 142 and len(names) == len(set(names))
            and set(names) == set(expected) and all(case.get('passed') is True for case in cases),
            'Missing, duplicate or failed profile cases')
    require(report.get('base_transaction_sha256') == BASE_TRANSACTION, 'Profile baseline differs')
    require(report.get('powershell_executed') is True and report.get('powershell_version') == '7.4.6'
            and report.get('powershell_sha256') == PWSH_SHA, 'Actual pinned PowerShell evidence required')
    require(report.get('windows_game_executed') is False and report.get('gpu_executed') is False,
            'Unsupported profile test scope')
    probe = report.get('powershell_probe', {})
    require(probe.get('exit_code') == 0 and probe.get('version') == '7.4.6'
            and probe.get('sha256') == PWSH_SHA and probe.get('log') == 'powershell-version.log'
            and bool(probe.get('argv')), 'PowerShell probe is incomplete')
    logs = [checked_log(log_root, probe['log'], probe.get('log_sha256'))]
    require((log_root / probe['log']).read_text(encoding='utf-8').strip() == '7.4.6',
            'PowerShell version output differs')
    commands = report.get('commands', [])
    names = [command.get('log') for command in commands]
    require(len(names) == len(set(names)) and set(names) == set(COMMANDS),
            'Profile command evidence is incomplete')
    for command in commands:
        name = command['log']
        require(command.get('exit_code') == COMMANDS[name], 'Unexpected profile command result: ' + name)
        require(command.get('powershell_executed') is True
                and all(command.get(key) is False for key in ('windows_executed', 'game_executed', 'gpu_executed')),
                'Unsupported profile command execution scope')
        argv = command.get('argv', [])
        require(bool(argv) and argv[0] == probe['argv'][0], 'Profile command PowerShell identity differs')
        logs.append(checked_log(log_root, name, command.get('log_sha256')))
    return sorted(logs)

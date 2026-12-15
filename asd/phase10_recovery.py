"""Exercise Python cleanup with local mocks, without calling Windows or Direct3D."""
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import phase10 as j


class Injected(Exception):
    pass


def test(fault):
    with TemporaryDirectory(dir=Path.cwd()) as t, chdir(t):
        root = Path.cwd()
        marker = root / 'j-owned.txt'
        (root/'D3D12').mkdir()
        for f in [*j.DBS, 'lab.exe', 'D3D12/D3D12Core.dll']:
            (root/f).write_bytes(b'not executable')
        calls = []
        expected = [set(), set()]
        if fault in ('primary-collision', 'secondary-collision'):
            expected[fault == 'secondary-collision'].add('foreign')
        registrations = [owner.copy() for owner in expected]

        def mock(folder, op, side='A'):
            if folder.parent != root:
                raise RuntimeError('unexpected path')
            label = op + '-' + side
            calls.append(label)
            other = op.startswith('other-')
            op = op.removeprefix('other-')
            items = registrations[other]
            if op == 'empty' and 'foreign' in items:
                return 'action=empty apps=1'
            if 'foreign' in items:
                raise RuntimeError('attempt to modify pre-existing application')
            if op == 'add' or op.startswith('put'):
                if not marker.exists() or (other and not (folder/'separate').is_file()):
                    raise RuntimeError('missing recovery marker')
                if op == 'put0':
                    items.clear()
                items.add('A' if op == 'add' else 'B')
            if label == fault or (fault == 'final-remove' and label == 'remove-A' and calls.count(label) == 9):
                raise Injected()
            if op == 'remove-b':
                items.remove('B')
            if op == 'remove':
                items.clear()
            if op == 'empty' and items:
                raise RuntimeError('application remained')
            if op == 'scan':
                return ('J OBS side=A payload=full\n' if 'A' in items else '')+'J OBS side=B payload=single'
            return 'J REMOVED J ADDED J VERIFIED explorer=0 mask=7 action=empty apps=0'

        with patch.object(j, 'ROOT', root), patch.object(j, 'MARK', marker), patch.object(j, 'invoke', mock), \
                patch.object(j, 'run', side_effect=RuntimeError('no subprocess')), redirect_stdout(StringIO()):
            try:
                j.main()
            except RuntimeError as exc:
                if (fault, str(exc)) not in [('primary-collision', 'pre-existing app'),
                                              ('secondary-collision', 'second namespace collision')]:
                    raise
            except Injected:
                if fault == 'final-remove' and not marker.exists():
                    raise RuntimeError('failed cleanup lost its marker')
            else:
                if fault != 'normal':
                    raise RuntimeError('fault not triggered')
            j.cleanup()
            if fault in ('secondary-collision', 'other-empty-A') and 'other-remove-A' in calls:
                raise RuntimeError('removal before secondary ownership was established')
            if registrations != expected or marker.exists() or ('remove-A' in calls) != (fault != 'primary-collision'):
                raise RuntimeError('cleanup incomplete')
        print('J MOCK', fault, 'remove_attempts', calls.count('remove-A'), 'remaining',
              sum(len(have - keep) for have, keep in zip(registrations, expected)),
              'untouched', sum(map(len, expected)))


def retry(failures):
    # Exercise the actual invoke() timeout handling. A failed removal may
    # have committed before the child stopped. Either outcome must be safe.
    with TemporaryDirectory(dir=Path.cwd()) as t, chdir(t):
        root = Path.cwd()
        folder = root / ('ASDJ' + 'a'*32)
        folder.mkdir()
        (folder/'separate').touch()
        marker = root / 'j-owned.txt'
        marker.write_text(folder.name, encoding='ascii')
        pending = {'', 'other-'}
        calls = []

        def mock(exe, command, mode, timeout):
            if exe != folder/'A'/'lab.exe' or command != 'j' or timeout != 40:
                raise RuntimeError('unexpected command')
            calls.append(mode)
            owner = 'other-' if mode.startswith('other-') else ''
            if mode in failures and calls.count(mode) == 1:
                if failures[mode] == 'after':
                    pending.discard(owner)
                return -1, 'TIMEOUT', 40
            if mode == owner+'remove':
                pending.discard(owner)
                return 0, 'J REMOVED', 0
            if mode == owner+'empty' and owner not in pending:
                return 0, 'action=empty apps=0', 0
            raise RuntimeError('invalid sequence')

        with patch.object(j, 'ROOT', root), patch.object(j, 'MARK', marker), \
                patch.object(j, 'run', mock), redirect_stdout(StringIO()):
            try:
                j.cleanup()
            except (RuntimeError, ExceptionGroup) as exc:
                if '-1' not in repr(exc):
                    raise
            else:
                raise RuntimeError('timeout ignored')
            if not marker.exists() or not {'other-remove', 'remove'} <= set(calls):
                raise RuntimeError('owner skipped or marker lost after failure')
            if any(calls.count(op) != 1 for op in failures):
                raise RuntimeError('missed injected failure')
            attempt = len(calls)
            j.cleanup()
            expected = {'other-empty' if mode.startswith('other-') else 'empty' for mode in failures}
            if marker.exists() or pending or not expected <= set(calls[attempt:]):
                raise RuntimeError('retry did not confirm both owners clean')
            before = len(calls)
            j.cleanup()
            if len(calls) != before:
                raise RuntimeError('cleanup without marker invoked a process')
        print('J MOCK timeout', failures, 'both_attempted=1 retry_verified=1 pending=0')


if __name__ == '__main__':
    for fault in ['normal','add-A','read-A','runtime-A','unaware-A','plain-B','control-B',
                  'put0-A','scan-A','remove-b-A','final-remove','other-put0-A','other-read-A',
                  'primary-collision','secondary-collision','other-empty-A']:
        test(fault)
    for faults in [{'other-remove':'before'}, {'other-remove':'after'}, {'other-empty':'before'},
                   {'remove':'before'}, {'empty':'before'}, {'other-remove':'before', 'remove':'before'}]:
        retry(faults)

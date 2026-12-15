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
        registrations = [set(), set()]

        def mock(folder, op, side='A'):
            if folder.parent != root:
                raise RuntimeError('unexpected path')
            label = op + '-' + side
            calls.append(label)
            other = op.startswith('other-')
            op = op.removeprefix('other-')
            items = registrations[other]
            if op == 'add' or op.startswith('put'):
                if not marker.exists():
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
            except Injected:
                if fault == 'final-remove' and not marker.exists():
                    raise RuntimeError('failed cleanup lost its marker')
            else:
                if fault != 'normal':
                    raise RuntimeError('fault not triggered')
            j.cleanup()
            if any(registrations) or marker.exists() or not calls.count('remove-A'):
                raise RuntimeError('cleanup incomplete')
        print('J MOCK', fault, 'remove_attempts', calls.count('remove-A'), 'remaining', sum(map(len,registrations)))


if __name__ == '__main__':
    for fault in ['normal','add-A','read-A','runtime-A','unaware-A','plain-B','control-B',
                  'put0-A','scan-A','remove-b-A','final-remove','other-put0-A','other-read-A']:
        test(fault)

"""Exercise the Python cleanup paths without touching any Windows/D3D setting."""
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
        registered = 0

        def mock(folder, op, side='A'):
            nonlocal registered
            if folder.parent != root:
                raise RuntimeError('unexpected path')
            label = op + '-' + side
            calls.append(label)
            if op in ('add', 'add-b'):
                if not marker.exists():
                    raise RuntimeError('missing recovery marker')
                registered += 1
            if label == fault or (fault == 'first-remove' and label == 'remove-A' and calls.count(label) == 1):
                raise Injected()
            if op == 'remove-b':
                registered -= 1
            if op == 'remove':
                registered = 0
            if op == 'empty' and registered:
                raise RuntimeError('application remained')
            return 'J DISTINCT paths=2 J REMOVED J ADDED J VERIFIED explorer=0 mask=7 action=empty apps=0'

        with patch.object(j, 'ROOT', root), patch.object(j, 'MARK', marker), patch.object(j, 'invoke', mock), \
                patch.object(j, 'run', side_effect=RuntimeError('no subprocess')), redirect_stdout(StringIO()):
            try:
                j.main()
            except Injected:
                if fault == 'first-remove' and not marker.exists():
                    raise RuntimeError('failed cleanup lost its marker')
            else:
                if fault != 'normal':
                    raise RuntimeError('fault not triggered')
            j.cleanup()
            if registered or marker.exists() or calls.count('remove-A') != (2 if fault == 'first-remove' else 1):
                raise RuntimeError('cleanup incomplete')
        print('J MOCK', fault, 'remove_attempts', calls.count('remove-A'), 'remaining', int(registered))


if __name__ == '__main__':
    for fault in ['normal','add-A','read-A','runtime-A','unaware-A','plain-B','control-B','add-b-A','pair-A','remove-b-A','first-remove']:
        test(fault)

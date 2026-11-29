"""Exercise process-private Daniel settings with real children, files, runtime, and LMVD records."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import select
import subprocess
import tempfile

from test_daniel_bootstrap import runtime_boundary

ROOT = Path(__file__).resolve().parents[1]
BIRTH = 4294967617  # make truncation of FILETIME's high half observable


def compile_fixture(out):
    body = (ROOT/'OptiScaler/framegen/nvngx/DanielRuntime.cpp').read_text()
    source = (ROOT/'tests/daniel_session_hf7.cpp.in').read_text().replace('// @BOUNDARY@', runtime_boundary(ROOT))
    cpp = out/'session.cpp'
    cpp.write_text(source.replace('// @PRODUCTION@', re.sub(r'^\s*#include.*$', '', body, flags=re.M)))
    binary = out/'session'
    subprocess.run(['c++', '-std=c++20', '-O1', '-pthread', '-I'+str(ROOT/'OptiScaler'),
                    str(cpp), '-o', str(binary)], check=True)
    return binary


@contextmanager
def child(binary, case, root, pid, birth=BIRTH):
    with subprocess.Popen([binary, case, root, str(pid), str(birth)], text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        def command(value):
            proc.stdin.write(value+'\n')
            proc.stdin.flush()
            assert select.select([proc.stdout], [], [], 8)[0], f'child timeout: {value}'
            result = proc.stdout.readline()
            assert result, f'child exited during {value}'
            return result.rstrip('\n')
        try:
            yield command
        finally:
            proc.stdin.close()
            proc.wait(timeout=10)
            assert proc.returncode == 0, proc.returncode


def files(root, pid, birth=BIRTH):
    base = root/f'mod/DanielMFG/sessions/{pid}-{birth}'
    return [base/'store', base/'neuralhub.ini', base/'daniel-mfg.log',
            root/'mod/DanielMFG/runtime', root/'mod/DanielMFG/data', root/'game']


def provider(path, selected):
    assert f'[Enhancement]\nProvider={selected}\n' in path.read_text(), (path, selected)


def pair(binary, root, reuse):
    pids = [17, 17 if reuse else 18]
    births = [BIRTH, BIRTH+1 if reuse else BIRTH]
    a, b = (files(root, pid, birth) for pid, birth in zip(pids, births))
    with child(binary, 'success', root, pids[0], births[0]) as first, \
         child(binary, 'success', root, pids[1], births[1]) as second:
        assert first('boot') == second('boot') == '1'
        for cmd, expected in [(first, a), (second, b)]:
            paths = list(map(Path, cmd('paths').split('\t')))
            assert paths == expected, (paths, expected)
        assert first('enable') == '1'
        provider(a[1], 'DLSS-NR')
        provider(b[1], 'Off')
        assert second('enable') == first('disable') == '1'
        provider(a[1], 'Off')
        provider(b[1], 'DLSS-NR')
        assert (a[0]/'settings.ini').read_bytes() == (b[0]/'settings.ini').read_bytes()


def fingerprint(target):
    value = 14695981039346656037
    for byte in str(target).encode('utf-16-le'):
        value = ((value ^ byte)*1099511628211) & ((1 << 64)-1)
    return value


def denial(binary, root, case):
    expected = files(root, 17)
    global_ini, game_ini = expected[0]/'settings.ini', expected[1]
    role, target = (1, global_ini) if case == 'deny-global' else (2, game_ini)
    obj = fingerprint(target)

    def records(cmd):
        return [list(map(int, event.split(','))) for event in cmd('evidence').split()]

    with child(binary, 'success', root, 18) as healthy, child(binary, case, root, 17) as cmd:
        assert healthy('boot') == '1'
        assert cmd('boot') == '0'
        failed = records(cmd)
        # Published LMVD v1 IDs: Write, Flush and Replace.
        for site in (67, 68, 69):
            assert any(r[0] == site and r[1] & 33 == 33 and r[2:4] == [role, obj]
                       for r in failed), (site, failed)
        # Replace returns FALSE, with the exact Win32 denial in auxiliaryError.
        assert any(r[0] == 69 and r[1] & 41 == 41 and r[2:] == [role, obj, 5, 2, 8, 0]
                   for r in failed), failed
        assert healthy('enable') == '1'
        assert cmd('retry') == '1'
        assert list(map(Path, cmd('paths').split('\t'))) == expected
        provider(files(root,18)[1], 'DLSS-NR')
        provider(game_ini, 'Off')
        verified = records(cmd)
        for file_role, path in [(1, global_ini), (2, game_ini)]:
            assert any(r[0] == 63 and r[1] & 33 == 33 and r[2:4] == [file_role, fingerprint(path)]
                       and r[5] == 1 for r in verified), (path, verified)


def links(binary, root, case):
    mode, what = case.split('-')
    session = files(root, 17)[1].parent
    directory = {'sessions': session.parent, 'child': session, 'store': session/'store',
                 'daniel': session.parent.parent}[what]
    with child(binary, 'success', root, 17) as cmd:
        if mode == 'live':
            assert cmd('boot') == '1'
        directory.parent.mkdir(parents=True, exist_ok=True)
        external = root/'external'
        if directory.exists():
            directory.rename(external)
        else:
            external.mkdir()
        directory.symlink_to(external, target_is_directory=True)
        def snapshot():
            return {p.relative_to(external): hashlib.sha256(p.read_bytes()).digest() if p.is_file() else None
                    for p in external.rglob('*')}
        before = snapshot()
        assert cmd('boot' if mode == 'boot' else 'change') == '0', case
        assert before == snapshot(), 'altered redirected target'


def directory_retry(binary, root, case):
    expected = files(root, 17)
    session = expected[1].parent
    boundary = 'deny-session-open' if case == 'retry-open' else 'deny-session-info'
    with child(binary, boundary, root, 17) as cmd:
        assert cmd('boot') == '0', 'directory verification failure started the host'
        assert session.is_dir() and not list(session.iterdir()), 'failed before exclusive creation or after file writes'
        if case == 'retry-redirected':
            outside = root/'outside'
            session.rename(outside)
            session.symlink_to(outside, target_is_directory=True)
            assert cmd('retry') == '0', 'retry followed a redirected process directory'
            assert not list(outside.iterdir()), 'retry wrote through the redirected directory'
        else:
            retry = cmd('retry')
            assert retry == '1', f'boot=0 retry={retry}, created process directory was stranded'
            assert list(map(Path, cmd('paths').split('\t'))) == expected
            provider(expected[1], 'Off')


def linked_file(binary, root, filename):
    # The initial replace denial creates an owned session that may be retried.
    with child(binary, 'deny-global', root, 17) as cmd:
        assert cmd('boot') == '0'
        base = files(root, 17)[1].parent
        target = base/filename
        target.parent.mkdir(parents=True, exist_ok=True)
        outside = root/'outside.txt'
        outside.write_text('UNTOUCHED')
        os.link(outside, target)
        assert cmd('retry') == '0', filename
        assert outside.read_text() == 'UNTOUCHED'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    binary = compile_fixture(out)
    cases = ['pair', 'pid-reuse', 'deny-global', 'deny-game', 'zero-pid', 'zero-birth', 'times-denied',
             'retry-open','retry-info','retry-redirected',
             'preexisting-child','hardlink-log','hardlink-global','hardlink-game',
             *[f'{mode}-{what}' for mode in ('boot', 'live') for what in ('daniel','sessions','child','store')]]
    errors = {}
    for case in cases:
        root = Path(tempfile.mkdtemp(prefix=case+'-', dir=out))
        subprocess.run([binary, 'install', root, '12', str(BIRTH)], check=True)
        try:
            if case in ('pair','pid-reuse'):
                pair(binary, root, case == 'pid-reuse')
            elif case.startswith('retry-'):
                directory_retry(binary, root, case)
            elif case.startswith('hardlink-'):
                linked_file(binary, root, {'hardlink-log':'daniel-mfg.log','hardlink-global':'store/settings.ini',
                                           'hardlink-game':'neuralhub.ini'}[case])
            elif case == 'preexisting-child':
                files(root,17)[1].parent.mkdir(parents=True)
                with child(binary,'success',root,17) as cmd:
                    assert cmd('boot') == '0'
            elif case.startswith('deny-'):
                denial(binary, root, case)
            elif case in ('zero-pid','zero-birth','times-denied'):
                with child(binary, case, root, 0 if case=='zero-pid' else 17,
                           0 if case=='zero-birth' else BIRTH) as cmd:
                    assert cmd('boot') == '0', case
                assert not (root/'mod/DanielMFG/sessions').exists()
            else:
                links(binary, root, case)
            assert not (root/'mod/DanielMFG/neuralhub.ini').exists(), 'shared mutable game INI'
        except Exception as error:
            errors[case] = repr(error)
        print(case, errors.get(case, 'PASS'), flush=True)
    (out/'results.json').write_text(json.dumps({'cases': cases, 'failures': errors}, indent=2)+'\n')
    return int(bool(errors))

if __name__ == '__main__':
    raise SystemExit(main())

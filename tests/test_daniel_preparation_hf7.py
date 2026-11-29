#!/usr/bin/env python3
"""Exercise Daniel preparation's LMVD wire output at controlled DX12/FFX boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from test_daniel_session_hf7 import BIRTH, child, compile_fixture, files, provider
from test_nr_workspace103 import ROOT, workspace_unit

CASES = ('retire', 'retire-error', 'in-flight', 'carrier', 'previous-busy', 'previous-device',
         'exports', 'create', 'empty-context', 'observe', 'identity', 'output', 'staging',
         'conversion', 'fast-throw', 'fast-false', 'partial-output', 'partial-conversion',
         'outer-throw', 'ready')


def settings_only(out):
    binary = compile_fixture(out)
    root = Path(tempfile.mkdtemp(prefix='publication-', dir=out))
    subprocess.run([binary, 'install', root, '12', str(BIRTH)], check=True)
    with child(binary, 'success', root, 17) as cmd:
        assert cmd('boot') == cmd('enable') == '1', 'live settings were not published'
        provider(files(root, 17)[1], 'DLSS-NR')
        assert cmd('prepared') == '0', 'settings-file delivery claimed ready workspaces'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    unit = workspace_unit().split('int main(', 1)[0] + (ROOT/'tests/daniel_preparation_hf7.cpp.in').read_text()
    cpp, exe = out/'preparation.cpp', out/'preparation'
    cpp.write_text(unit)
    command = ['c++', '-std=c++20', '-O1', '-g', '-pthread', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all', '-fno-pie', '-no-pie', '-I'+str(ROOT/'OptiScaler'),
               '-I'+str(ROOT/'tests'), str(cpp), '-o', str(exe)]
    subprocess.run(command, check=True)
    rows = []
    for case in CASES:
        run = subprocess.run([exe, case], capture_output=True, text=True, timeout=15,
                             env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        output = run.stdout + run.stderr
        (out/(case+'.log')).write_text(output)
        print(output.strip(), flush=True)
        rows.append(dict(case=case, exit_code=run.returncode))
    settings_only(out)
    print('PASS settings-only', flush=True)
    rows.append(dict(case='settings-only', exit_code=0))
    (out/'results.json').write_text(json.dumps(dict(cases=rows, command=command,
        unit_sha256=hashlib.sha256(unit.encode()).hexdigest()), indent=2)+'\n')
    return int(any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())

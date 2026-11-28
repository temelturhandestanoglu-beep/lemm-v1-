#!/usr/bin/env python3
"""Exercise native DXGI hook selection and the production Present/factory forwarding callbacks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo):
        parser.error('Evidence must be outside the source tree')
    out.mkdir(parents=True, exist_ok=True)
    path = repo/'third_party/mochizuki/windows/src/pe/nr_asi_main.cpp'
    source = path.read_text()
    registry = source[source.index('enum DetourKind {'):source.index('// FSR frame generation paces')]
    hooks = source[source.index('std::atomic<bool> xe_proxies_seen'):source.index('// NR Control, drawn by this module')]
    start = source.index('{   // whose Present this is:')
    lookup = source[source.index('void* fn = ', start):source.index(';', source.index('void* fn = ', start))+1]
    fixture = Path(__file__).with_name('mochi110_hotfix_hooks.cpp.in')
    unit = fixture.read_text().replace('/* ACTUAL REGISTRY */', registry).replace('/* ACTUAL HOOKS */', hooks)
    unit = unit.replace('/* PRESENT OWNER LOOKUP */', lookup)
    cases = ('folded-present', 'folded-method-kinds', 'factory-return', 'two-vtables', 'protected-entry',
             'competing-writer', 'system-path', 'system-path-extended', 'system-path-short', 'local-dxgi', 'local-dxgi-extended',
             'present-lease', 'test-present', 'admitted-pending', 'system-failure', 'foreign-system-hook')
    with tempfile.TemporaryDirectory(dir=out) as work:
        cpp, exe = Path(work)/'fixture.cpp', Path(work)/'fixture'
        cpp.write_text(unit)
        command = ['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                   '-fno-sanitize-recover=all','-pthread',str(cpp),'-o',str(exe)]
        compile_run = subprocess.run(command, capture_output=True, text=True)
        (out/'compile.log').write_text(compile_run.stdout+compile_run.stderr)
        results = []
        if compile_run.returncode == 0:
            for case in cases:
                run = subprocess.run([str(exe),case], capture_output=True, text=True, timeout=10)
                results.append(dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr))
                print(case, run.returncode, run.stdout.strip() or run.stderr.strip())
        else:
            print(compile_run.stderr)
    passed = len(results)==len(cases) and all(row['exit_code']==0 for row in results)
    report = dict(passed=passed, source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
                  source_sha256=sha(path.read_bytes()),fixture_sha256=sha(fixture.read_bytes()),unit_sha256=sha(unit.encode()),
                  registry_sha256=sha(registry.encode()),hooks_sha256=sha(hooks.encode()),owner_lookup=lookup,
                  compile_command=command,compile_exit=compile_run.returncode,cases=results,
                  windows_executed=False,gpu_executed=False,vendor_executed=False,
                  scope='Production registration and Present/factory detours; CPU doubles for Win32, MinHook, admission and presentation boundaries. Shared body represented by the same function address, without linker ICF or patching machine code.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())

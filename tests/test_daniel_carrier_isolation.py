#!/usr/bin/env python3
"""Execute the two production FFX scanners and Daniel readiness at controlled OS hook boundaries.

The immutable --baseline must reproduce three private-carrier failures; the
current implementation must keep the carrier untouched without losing game FFX
hooks. This does not execute Windows, MinHook machine-code patching or the host.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_lmxxf_own_submit import function

ROOT = Path(__file__).resolve().parents[1]
BASELINE = 'd38da913800c079f1072d9fb8761a101818a56cc'
CASES = tuple(f'normal-{kind}-{markers}' for kind in range(3) for markers in range(7)) + (
    'preloaded-carrier', 'late-carrier', 'host-first')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', action='store_true', help='Use the immutable pre-fix production bodies; expected red')
    parser.add_argument('--standalone', action='store_true', help='Check that the non-embedded scanner behavior is preserved')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo):
        parser.error('Test evidence must be outside the source tree')
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        'main': 'third_party/mochizuki/windows/src/pe/nr_asi_main.cpp',
        'hud': 'third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp',
        'runtime': 'OptiScaler/framegen/nvngx/DanielRuntime.cpp',
    }
    bodies = {name: subprocess.check_output(['git', 'show', f'{BASELINE}:{path}'], cwd=repo, text=True)
              if args.baseline else (repo / path).read_text() for name, path in paths.items()}
    parts = {
        'MAIN_SCAN': function(bodies['main'], 'void hook_fg_library(HMODULE m)'),
        'HUD_SCAN': function(bodies['hud'], 'void fg_hook_libraries()'),
        'HOOK_CODE': function(bodies['hud'], 'bool hook_code(void* fn'),
        'HOOK_EXPORT': function(bodies['hud'], 'bool hook_export(HMODULE m'),
        'READY': function(bodies['runtime'], 'bool NrCarrierHooksReady()'),
        'PRIVATE_CARRIER': '',
    }
    helper = 'third_party/mochizuki/windows/src/pe/nr_embedded_ffx_scope.h'
    if not args.baseline and (repo / helper).exists():
        paths['helper'] = helper
        bodies['helper'] = (repo / helper).read_text()
        parts['PRIVATE_CARRIER'] = 'namespace nr::embedded {\n' + function(
            bodies['helper'], 'inline bool IsPrivateNrCarrier(HMODULE module)') + '\n}\n'
    fixture = Path(__file__).with_name('daniel_carrier_isolation.cpp.in')
    unit = fixture.read_text()
    for name, body in parts.items():
        unit = unit.replace('// @' + name + '@', body)
    source, binary = out / 'carrier-isolation.cpp', out / 'carrier-isolation'
    source.write_text(unit)
    command = [os.environ.get('CXX', 'c++'), '-std=c++20', '-O1', '-g1', '-pthread',
               '-Wall', '-Wextra', '-Werror', f'-DNR_EMBEDDED_OWNER={0 if args.standalone else 1}',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
               str(source), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(built.stdout + built.stderr)
    runs = []
    cases = ('preloaded-carrier',) if args.standalone else CASES
    if built.returncode:
        print(built.stderr)
    else:
        for case in cases:
            run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            output = run.stdout + run.stderr
            runs.append(dict(case=case, exit_code=run.returncode, output=output))
            (out / (case + '.log')).write_text(output)
            print(output, end='')
    exit_code = int(bool(built.returncode) or len(runs) != len(cases) or any(run['exit_code'] for run in runs))
    log_paths = [out / 'compile.log'] + [out / (run['case'] + '.log') for run in runs]
    result = dict(passed=exit_code == 0, process_exit_code=exit_code,
                  source_revision=BASELINE if args.baseline else subprocess.check_output(
                      ['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip(),
                  log_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in log_paths},
                  compile_exit_code=built.returncode, compile_command=command, cases=runs,
                  reference=BASELINE if args.baseline else None,
                  embedded=not args.standalone,
                  production_sha256={paths[name]: hashlib.sha256(body.encode()).hexdigest()
                                     for name, body in bodies.items()},
                  extracted_body_sha256={name: hashlib.sha256(body.encode()).hexdigest()
                                         for name, body in parts.items()},
                  fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                  unit_sha256=hashlib.sha256(unit.encode()).hexdigest(),
                  windows_executed=False, gpu_executed=False, real_host_executed=False,
                  real_minhook_executed=False,
                  controlled_boundaries=['module inventory/export addresses',
                                         'MinHook registration and in-place byte changes',
                                         'host startup-ready and scope-intact gates',
                                         'FFX detour function targets, not dispatch execution',
                                         'OptiScaler Detours trampoline inspection returns absent'])
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())

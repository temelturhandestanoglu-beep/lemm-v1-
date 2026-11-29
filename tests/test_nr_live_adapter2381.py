#!/usr/bin/env python3
"""Execute the production owner transition and native drain with CPU-controlled receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from test_lmxxf_own_submit import function

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'OptiScaler/dlssnr/backend'
MOCHI = ROOT / 'third_party/mochizuki/windows/src'
REFERENCE = '5366a762494729e3e8c5c15e19392a5218b1ee59'
PROFILE_CASES = ('profiles', 'all-pairs', 'failed-target', 'fence-drain', 'present-routing',
                 'cancel-off-candidate', 'disabled-profile', 'source-retirement')
REFERENCE_CASES = ('native-cold', 'native-completed-before-select', 'daniel-stale-completion')
DRAIN_CASES = ('native-callback', 'native-receipt', 'native-stale-receipt',
               'native-cancel-reselect', 'native-tail', 'native-worker', 'native-unknown-submit')


def methods(body, markers):
    return '\n'.join(function(body, marker) for marker in markers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--reference-104', action='store_true',
                        help='Use immutable 1.04 Present/selector/config with the same already-drained inputs')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    selector = BACKEND / 'Selector.cpp'
    config = ROOT / 'OptiScaler/Config.cpp'
    present = ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h'
    native = BACKEND / 'MochizukiNative.cpp'
    route = BACKEND / 'MochizukiRouteController.cpp'
    bodies = {path: path.read_text() for path in (native, route, selector, config, present)}
    if args.reference_104:
        for path in (selector, config, present):
            bodies[path] = subprocess.check_output(
                ['git', 'show', f'{REFERENCE}:{path.relative_to(ROOT)}'], cwd=ROOT, text=True)
    selected = re.sub(r'^\s*#include.*$', '', bodies[selector], flags=re.M)
    settings = methods(bodies[config], ('bool Config::QueueNrEngine(', 'DlssNr::Backend::Profiles::Shared Config::NrProfile('))
    owner = methods(bodies[present], ('bool UpdateNr(', 'bool RetireNrSource(', 'void PollNrRetirement('))
    registry = methods(bodies[present], (name+'\n{' for name in
                       ('inline bool ClaimDanielSource(Context* owner)', 'inline void ReleaseDanielSource(Context* owner)')))
    native_methods = methods(bodies[native], (
        'mochi::native::AdmissionGate& owner()', 'const char* reason_text(', 'int state_result(',
        'int snapshot(', 'int resume(', 'int stop(', 'int poll(', 'void observe('))
    route_methods = methods(bodies[route], (
        'Coordinator& Owner()', 'void Invalidate()', 'int MOCHI_NATIVE_CALL AdmitNative(', 'bool PollNative(',
        'void MochizukiSelectionChanged()', 'bool MochizukiNativeDrained()', 'bool MochizukiCompatibilityRequested()',
        'std::uint64_t MochizukiFrameEnter(', 'void MochizukiFrameExit('))
    tests = ROOT / 'tests'
    harness = (tests / 'nr_native_drain_fixture.cpp.in').read_text()
    harness = harness.replace('// @NATIVE_METHODS@', native_methods)
    harness = harness.replace('// @COORDINATOR@', function(bodies[route], 'struct Coordinator\n')+';')
    source = out / 'live-adapter.cpp'
    source.write_text((tests / 'nr_live_adapter2381.cpp.in').read_text()
                      .replace('// @CONFIG@', settings).replace('// @SELECTOR@', selected)
                      .replace('// @OWNER_METHODS@', owner).replace('// @SOURCE_REGISTRY@', registry)
                      .replace('// @NATIVE_DRAIN_FIXTURE@', harness.replace('// @ROUTE_METHODS@', route_methods))
                      .replace('// @DANIEL_TRANSITION_CASES@', (tests / 'nr_daniel_transition_cases.cpp.in').read_text()))
    binary = out / 'live-adapter'
    command = ['c++', '-include', str(tests / 'present_progress_fixture.h'), '-std=c++20',
               '-O1', '-g1', '-pthread', '-Wall', '-Wextra', '-Werror', '-DNR_EMBEDDED_OWNER=1',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
               '-I'+str(ROOT / 'OptiScaler'), '-I'+str(BACKEND), '-I'+str(MOCHI / 'core'),
               '-I'+str(MOCHI / 'pe'), str(source), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(built.stdout+built.stderr)
    records = []
    if built.returncode:
        print(built.stderr)
    else:
        cases = REFERENCE_CASES if args.reference_104 else PROFILE_CASES + REFERENCE_CASES + DRAIN_CASES
        for case in cases:
            run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=15,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            output = run.stdout+run.stderr
            records.append(dict(case=case, exit_code=run.returncode, output=output))
            (out / (case+'.log')).write_text(output)
            print(case, run.returncode, output.strip())
    result = dict(compile_exit_code=built.returncode, compile_command=command, cases=records,
                  reference_present_config_selector=REFERENCE if args.reference_104 else None,
                  production_sha256={str(path.relative_to(ROOT)): hashlib.sha256(body.encode()).hexdigest()
                                     for path, body in bodies.items()},
                  fixture_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  windows_executed=False, gpu_executed=False, real_host_executed=False)
    (out / 'results.json').write_text(json.dumps(result, indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in records))


if __name__ == '__main__':
    raise SystemExit(main())

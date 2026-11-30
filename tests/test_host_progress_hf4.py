#!/usr/bin/env python3
"""Exercise production journal substage publication and unwind across a blocked CPU callback."""
import argparse
import os
from pathlib import Path
import subprocess
from test_present_guide_safety import block

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/host_progress_win_boundary'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--present', type=Path, default=ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h')
    parser.add_argument('--backend', type=Path, default=ROOT / 'OptiScaler/dlssnr/backend/LmxxfBackend.cpp')
    parser.add_argument('--consumer-only', action='store_true')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if not args.consumer_only:
        present = args.present.read_text()
        unit = (FIXTURE / 'prepare.cpp.in').read_text()
        from test_f5_preparation_hf6 import immediate_preparation
        unit = unit.replace("// @IMMEDIATE_PREPARATION@", immediate_preparation(ROOT, "Device"))
        unit = unit.replace('// @PRODUCTION_NATIVE@', block(present, '    void CopyNativeMotion('))
        unit = unit.replace('// @PRODUCTION_PREPARE@', block(present, '    GuideFrame PrepareGuides('))
        from f5_auto_ffx_fixture import render
        unit = render(unit, present)
        source, binary = out / 'prepare.cpp', out / 'prepare-boundary'
        source.write_text(unit)
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-pthread', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(FIXTURE),
                        '-I' + str(ROOT / 'OptiScaler'), str(source), '-o', str(binary)], check=True)
        failed = []
        for case in ('motion-clear', 'depth-copy', 'depth-region', 'native-copy', 'init-failure', 'throw', 'provider'):
            run = subprocess.run([str(binary), case], timeout=15, env={**os.environ, 'ASAN_OPTIONS':'detect_leaks=0'})
            if run.returncode:
                failed.append(case)
        if failed:
            raise SystemExit('PrepareGuides failed: ' + ', '.join(failed))
        if args.prepare_only:
            return
    backend = args.backend.read_text()
    accepted = backend[backend.index('const bool acceptedWork=finishConsumer ?'):backend.index('        if(beforeConsumer)')]
    consumer = out / 'consumer.cpp'
    consumer.write_text((FIXTURE / 'consumer.cpp.in').read_text().replace('@ACCEPTED_WORK@', accepted))
    consumer_binary = out / 'consumer-boundary'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-pthread', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(FIXTURE),
                    '-I' + str(ROOT / 'OptiScaler'), str(consumer), '-o', str(consumer_binary)], check=True)
    subprocess.run([str(consumer_binary)], check=True, timeout=30, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
    print('PASS real SubmitOwnLists consumer call exposes blocked Close through nested legacy phase')
    if args.consumer_only:
        return
    binary = out / 'detail-boundary'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-pthread', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(FIXTURE),
                    '-I' + str(ROOT / 'OptiScaler'), str(FIXTURE / 'details.cpp'), '-o', str(binary)],
                   check=True)
    subprocess.run([str(binary)], check=True, timeout=30, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
    present = args.present.read_text()
    status = present[present.index('inline std::mutex shownMutex;'):present.index('inline void Report(std::string message)')]
    source = out / 'status.cpp'
    source.write_text((FIXTURE / 'status.cpp.in').read_text().replace('@STATUS_SOURCE@', status))
    binary = out / 'status-boundary'
    subprocess.run(['c++', '-std=c++20', '-O0', '-pthread', '-Wall', '-Wextra', '-Werror',
                    '-I' + str(ROOT / 'OptiScaler'), str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=15)
    print('PASS status reader inside locked string copy does not stall graphics lock release')
    print('PASS blocked operation, legacy reader word, thread/identity guards, nested time/detail, failure and LastError')


if __name__ == '__main__':
    main()

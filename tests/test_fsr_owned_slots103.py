#!/usr/bin/env python3
"""Actual FSR owned-list methods and actual use registry; native D3D boundaries only are modeled."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess

from test_custom_fg_runtime import block

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    paths = ['OptiScaler/framegen/ffx/FSRFG_Dx12.cpp', 'OptiScaler/framegen/ffx/FSRFG_Dx12.h',
             'OptiScaler/framegen/IFGFeature_Dx12.cpp',
             'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h',
             'OptiScaler/framegen/lifecycle/GpuUseTracker103.inc']
    texts = {path: (ROOT / path).read_text() for path in paths}
    hashes = {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}
    fsr, base, lifecycle = texts[paths[0]], texts[paths[2]], texts[paths[3]]
    sections = {'LIFECYCLE': lifecycle[lifecycle.index('namespace FrameLifecycle::Dx12'):],
                'CREATE': block(fsr, 'void FSRFG_Dx12::CreateObjects('),
                'RELEASE': block(fsr, 'void FSRFG_Dx12::ReleaseObjects('),
                'EXECUTE': block(fsr, 'bool FSRFG_Dx12::ExecuteCommandList('),
                'ROOM': block(base, 'bool IFGFeature_Dx12::OwnedRecordingRoom103('),
                'END': block(base, 'bool IFGFeature_Dx12::EndOwnedRecording103(')}
    legacy = 'bool FSRFG_Dx12::BeginPrepare103(' not in fsr
    if legacy:
        # RED uses the original complete allocator/list reset block, unchanged.
        dispatch = block(fsr, 'bool FSRFG_Dx12::Dispatch(')
        start = dispatch.index('        auto allocator = _fgCommandAllocator[fIndex];')
        end = dispatch.index('        dfgPrepare.commandList =', start)
        sections['BEGIN'] = ('bool FSRFG_Dx12::BeginPrepare103(int fIndex)\n{\n' +
                             dispatch[start:end] + 'return true;\n}\n')
        sections['CANCEL'] = 'bool FSRFG_Dx12::CancelPrepare103(int, bool) { return false; }'
        sections['CREATE_SLOT'] = ''
        sections['RELEASE_SLOTS'] = ''
    else:
        for key, name in [('BEGIN', 'BeginPrepare103'), ('CANCEL', 'CancelPrepare103'),
                          ('CREATE_SLOT', 'CreatePrepareSlot103')]:
            sections[key] = block(fsr, f'bool FSRFG_Dx12::{name}(')
        sections['RELEASE_SLOTS'] = block(fsr, 'void FSRFG_Dx12::ReleasePrepareSlots103(')
    fixture = (ROOT / 'tests/fsr_owned_slots103.cpp.in').read_text()
    for key, value in sections.items():
        fixture = fixture.replace('// @' + key + '@', value)
    fixture = fixture.replace('// @LEGACY@', '#define LEGACY_PREPARE103 ' + str(int(legacy)))
    cpp, binary = args.out / 'fsr_owned.cpp', args.out / 'fsr_owned'
    cpp.write_text(fixture)
    command = shlex.split(os.environ.get('CXX', 'c++')) + [
        '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined',
        '-fno-sanitize-recover=all', '-fno-pie', '-no-pie', '-pthread',
        '-I' + str(ROOT), '-I' + str(ROOT / 'OptiScaler'), str(cpp), '-o', str(binary)]
    cases = ['pending-allocator', 'submit-proof', 'progress', 'cancel-unexposed', 'cancel-sdk',
             'failed-close', 'failed-reset', 'failed-signal', 'signal-recovery', 'teardown-pending',
             'removed', 'missing-queue', 'create-pressure', 'create-failure', 'retired-pressure',
             'release-worker', 'queue-pin']
    results = []
    env = {**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0', 'LSAN_OPTIONS': 'detect_leaks=0'}
    for name, cmd in [('compile', command)] + [(case, [str(binary), case]) for case in cases]:
        run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env, timeout=90)
        (args.out / (name + '.log')).write_text(run.stdout + run.stderr)
        print(name, run.returncode, (run.stdout + run.stderr)[-1200:], flush=True)
        results.append({'name': name, 'exit_code': run.returncode, 'command': cmd})
        if name == 'compile' and run.returncode:
            break
    unchanged = hashes == {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}
    report = {'passed': unchanged and len(results) == len(cases) + 1 and all(r['exit_code'] == 0 for r in results),
              'cases': len(cases), 'legacy_reset_block': legacy, 'source_unchanged': unchanged,
              'source_sha256': hashes, 'section_sha256': {
                  key: hashlib.sha256(value.encode()).hexdigest() for key, value in sections.items()},
              'scope': 'Actual FSR methods and GPU-use registry; CPU native-call boundary model; no Windows/GPU run',
              'results': results}
    (args.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())

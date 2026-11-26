#!/usr/bin/env python3
"""Exercise FG command-object creation and ownership through counted CPU COM boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess

from test_custom_fg_runtime import block


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)

    paths = {
        'base': 'OptiScaler/framegen/IFGFeature.cpp',
        'header': 'OptiScaler/framegen/IFGFeature.h',
        'dx12': 'OptiScaler/framegen/IFGFeature_Dx12.cpp',
        'dlssg': 'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp',
        'fsrfg': 'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp',
        'xefg': 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp',
        'sys': 'OptiScaler/SysUtils.h',
    }
    texts = {key: (args.repo / path).read_bytes().decode() for key, path in paths.items()}
    sections = {
        'PROBE': block(texts['base'], 'bool IFGFeature::CheckForRealObject('),
        'COPY_CREATE': block(texts['dx12'], 'bool IFGFeature_Dx12::InitCopyCmdList('),
        'COPY_DESTROY': block(texts['dx12'], 'void IFGFeature_Dx12::DestroyCopyCmdList('),
        'PRESENT_DESTROY': block(texts['dx12'], 'void IFGFeature_Dx12::ReleasePresentCommandLists('),
        'RECOVER_SIGNAL': block(texts['dx12'], 'bool IFGFeature_Dx12::RecoverSCSignal('),
        'FSRFG_DESTROY': block(texts['fsrfg'], 'void FSRFG_Dx12::ReleaseObjects('),
        'FSRFG_CREATE_SLOT': block(texts['fsrfg'], 'bool FSRFG_Dx12::CreatePrepareSlot103(')
            if 'bool FSRFG_Dx12::CreatePrepareSlot103(' in texts['fsrfg'] else '',
        'FSRFG_DESTROY_SLOTS': block(texts['fsrfg'], 'void FSRFG_Dx12::ReleasePrepareSlots103(')
            if 'void FSRFG_Dx12::ReleasePrepareSlots103(' in texts['fsrfg'] else '',
        'BUFFER_COUNT': re.search(r'^#define BUFFER_COUNT \d+', texts['sys'], re.M)[0],
        'SAFE_RELEASE': re.search(r'^#define SAFE_RELEASE\(p\).*\n(?:.*\\\n)*[^\n]*', texts['sys'], re.M)[0],
    }
    for backend in ('DLSSG', 'FSRFG', 'XeFG'):
        sections[backend.upper() + '_CREATE'] = block(
            texts[backend.lower()], f'void {backend}_Dx12::CreateObjects(')

    # The same test builds against the pre-fix source, where the template is absent.
    helper = re.search(r'template\s*<[^>]+>\s*(?:bool|void)\s+ReplaceWithRealObject\(', texts['header'])
    sections['REPLACE'] = block(texts['header'], helper[0]) if helper else ''
    runner = Path(__file__)
    fixture_path = runner.with_name('fg_owned_proxy236.cpp.in')
    fixture_bytes = fixture_path.read_bytes()
    fixture = fixture_bytes.decode()
    unit = out / 'fg_owned_proxy236.cpp'
    for key, source in sections.items():
        fixture = fixture.replace('// @' + key + '@', source)
    unit.write_text(fixture)

    binary = out / 'fg_owned_proxy236'
    command = shlex.split(os.environ.get('CXX', 'c++')) + [
        '-std=c++20', '-g', '-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
        '-fno-pie', '-no-pie', str(unit), '-o', str(binary),
    ]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    cases = []
    if build.returncode:
        print(build.stderr)
    else:
        # Reference assertions detect leaks before fixture cleanup. LSan requires ptrace.
        env = {**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'}
        for owner in ('copy', 'dlssg', 'fsrfg', 'xefg'):
            for mode in ('proxy', 'native', 'same-object', 'qi-failure'):
                result = subprocess.run([str(binary), owner, mode], capture_output=True, text=True, env=env)
                output = (result.stdout + result.stderr).strip()
                cases.append({'owner': owner, 'mode': mode, 'exit_code': result.returncode, 'output': output})
                print(owner, mode, result.returncode, output)
    revision = subprocess.run(['git', '-C', str(args.repo), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    report = {
        'revision': revision.stdout.strip() if revision.returncode == 0 else None,
        'cases': cases,
        'passed': sum(case['exit_code'] == 0 for case in cases),
        'total': len(cases),
        'runner_sha256': hashlib.sha256(runner.read_bytes()).hexdigest(),
        'fixture_sha256': hashlib.sha256(fixture_bytes).hexdigest(),
        'compile_command': command,
        'compile_exit_code': build.returncode,
        'production_sha256': {paths[key]: hashlib.sha256(source.encode()).hexdigest() for key, source in texts.items()},
        'section_sha256': {key: hashlib.sha256(source.encode()).hexdigest() for key, source in sections.items()},
        'test_unit_sha256': hashlib.sha256(unit.read_bytes()).hexdigest(),
        'windows_executed': False,
        'gpu_executed': False,
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(build.returncode != 0 or any(case['exit_code'] != 0 for case in cases))


if __name__ == '__main__':
    raise SystemExit(main())

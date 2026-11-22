#!/usr/bin/env python3
"""Exercise public NGX release/shutdown with the production checked FG lifecycle.

SDK return values, COM/GPU objects and the public provider boundary are injected.
Accepted off is not proof of next-Present application or GPU retirement.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from test_daniel_pending_retirement import compose, function


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture, methods = compose(repo)
    extra = r'''
enum class Upscaler{DLSS};enum class API{DX12};
static int sourceDestroyed=0,localFeatureStops=0,nativeStops=0,nativeStops1=0;
static int providerStops=0,providerStops1=0,providerValidations=0;
static bool providerClosed=false,nativeInited=true;
struct Feature{virtual ~Feature(){++sourceDestroyed;}Upscaler GetUpscalerType(){return Upscaler::DLSS;}API Api(){return API::DX12;}};
struct DLSSFeatureDx12:Feature{void Shutdown(ID3D12Device*){++localFeatureStops;}};
struct DLSSG_Dx12;
'''
    fixture = fixture.replace('struct State{', extra+'\nstruct State{std::map<unsigned,bool> changeBackend;Feature* currentFeature=nullptr;bool nvngxDx12Inited=true;')
    assert 'DLSSG_Common* currentFG=nullptr;' in fixture
    fixture = fixture.replace('DLSSG_Common* currentFG=nullptr;', 'DLSSG_Dx12* currentFG=nullptr;')
    fixture = fixture.replace('struct Config{', 'struct Config{Opt<bool>DLSSEnabled{true};')
    source = (repo/'OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp').read_text()
    signatures = ['static NVSDK_NGX_Result PrepareDanielDx12Shutdown(',
                  'static NVSDK_NGX_Result ShutdownDx12Common(',
                  'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Shutdown(',
                  'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Shutdown1(',
                  'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_ReleaseFeature(']
    production = '\n'.join(function(source, sig) for sig in signatures if sig in source)
    cases = (repo/'tests/test_ngx_retirement_s12.cpp.in').read_text()
    registry = source[source.index('enum class Dx12HandleOwner'):source.index('static ID3D12Device* D3D12Device')]
    cases = cases.replace('// @DX12_HANDLE_REGISTRY@', registry)
    unit = out/'public_ngx.cpp'
    unit.write_text(fixture+'\n'+cases.replace('// @PUBLIC_NGX@', production))
    binary = out/'public_ngx'
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
               '-Wno-unused-parameter', '-Wno-unused-variable', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all', '-fno-pie', '-no-pie', '-pthread',
               '-I'+str(repo/'OptiScaler'), '-I'+str(repo/'external/streamline'),
               '-I'+str(repo/'external/nvngx_dlss_sdk'), str(unit), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    names = ['release-success', 'release-off-refused', 'release-busy', 'release-retry',
             'release-owned-params', 'release-borrowed-params', 'release-provider', 'release-null']
    names += [route+'-'+case for route in ['direct', 'typed'] for case in
              ['success', 'off-refused', 'off-refused-exit', 'cleanup-refused-exit',
               'busy', 'terminal-failure', 'late-host-failure', 'retry', 'success-exit', 'repeat-success']]
    names += ['typed-wrong-device', 'direct-repeat-new-fg', 'typed-repeat-new-fg',
              'direct-repeat-reused-address', 'typed-repeat-reused-address',
              'direct-repeat-epoch', 'typed-repeat-epoch', 'direct-repeat-preinit',
              'direct-repeat-new-source', 'typed-repeat-new-source',
              'direct-repeat-mode', 'typed-repeat-mode']
    records = []
    if built.returncode:
        print(built.stderr)
    else:
        for name in names:
            run = subprocess.run([str(binary), name], capture_output=True, text=True, timeout=15,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            row = dict(case=name, exit_code=run.returncode, output=run.stdout+run.stderr)
            records.append(row)
            (out/(name+'.log')).write_text(row['output'])
            print(name, run.returncode, row['output'].strip(), flush=True)
    paths = ['OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp', 'OptiScaler/framegen/dlssg/DLSSG_Common.cpp',
             'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp', 'OptiScaler/framegen/IFGFeature.cpp']
    report = dict(compile_exit_code=built.returncode, command=command, cases=records,
                  production_sha256={p: hashlib.sha256((repo/p).read_bytes()).hexdigest() for p in paths},
                  extracted_sha256=hashlib.sha256((production+'\n'+'\n'.join(methods)).encode()).hexdigest(),
                  windows_executed=False, gpu_executed=False, real_host_executed=False,
                  scope='Complete public NGX release/shutdown and actual Common/Dx12 checked FG lifecycle. '
                        'Provider validation/host result, SDK options and graphics are controlled boundaries. '
                        'Accepted options do not establish next-Present application or GPU completion.')
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in records))


if __name__ == '__main__':
    raise SystemExit(main())

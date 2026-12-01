#!/usr/bin/env python3
"""Compile real XeSS input entry points with the shipped SDK types and injected COM/NGX."""
import argparse
import hashlib
import json
import os
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import subprocess

from test_daniel_pending_retirement import function


def without_includes(path):
    return '\n'.join(line for line in path.read_text().splitlines()
                     if not line.startswith(('#include', '#pragma once')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'd3d12.h').write_text('// COM device/resource model supplied by host fixture\n')
    inputs = repo / 'OptiScaler' / 'inputs'
    common = (inputs / 'XeSS_Common.cpp').read_text()
    names = ['DestroyContext', 'SetVelocityScale', 'GetVelocityScale', 'SetJitterScale',
             'GetJitterScale', 'SetExposureMultiplier', 'GetExposureMultiplier',
             'SetMaxResponsiveMaskValue', 'ForceLegacyScaleFactors']
    body = '\n'.join(function(common, 'xess_result_t hk_xess' + name + '(') for name in names)
    ngx = function((repo / 'OptiScaler/NVNGX_Parameter.h').read_text(), 'bool TryDestroyNGXParameters(')
    unit = (Path(__file__).with_name('xess_supplied22.cpp.in')).read_text().replace(
        '// @NGX_DESTROY@', 'template<class PFN_DestroyNGXParameters>\n' + ngx
    ).replace('// @API@', '\n'.join((without_includes(inputs/'XeSS_Base.h'),
                                      without_includes(inputs/'XeSS_Base.cpp'),
                                      without_includes(inputs/'XeSS_Dx12.cpp'), body)))
    provider = (inputs / 'NVNGX_DLSS_Dx12.cpp').read_text(errors='replace')
    registry = provider[provider.index('enum class Dx12HandleOwner'):provider.index('static ID3D12Device* D3D12Device')]
    unit = unit.replace('// @DX12_HANDLE_REGISTRY@', registry)
    native = ['NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_GetCapabilityParameters(',
              'static NVSDK_NGX_Result TryCreateOptiFeature(', 'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_CreateFeature(',
              'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_ReleaseFeature(',
              'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_EvaluateFeature(']
    unit = unit.replace('// @PROVIDER@', '\n'.join(function(provider, signature) for signature in native))
    feature_header = (repo/'OptiScaler/upscalers/IFeature.h').read_text()
    unit = unit.replace('// @COUNTER@', next(line for line in feature_header.splitlines() if 'handleCounter =' in line))
    unit = unit.replace('// @NEXT_ID@', function(feature_header, 'static unsigned int GetNextHandleId('))
    fg = (repo/'OptiScaler/framegen/nvngx/Nvngx_FG.cpp').read_text()
    fg_header = (repo/'OptiScaler/framegen/nvngx/Nvngx_FG.h').read_text()
    unit = unit.replace('// @FG_HANDLE@', function(fg_header, 'struct Nvngx_FG_Handle') + ';')
    fg_methods = ['std::shared_ptr<Nvngx_FG::Nvngx_FG_Handle> Nvngx_FG::findHandle(',
                  'NVSDK_NGX_Handle* Nvngx_FG::registerHandle(',
                  'NVSDK_NGX_Result Nvngx_FG::D3D12_CreateFeature(',
                  'NVSDK_NGX_Result Nvngx_FG::D3D12_EvaluateFeature(',
                  'NVSDK_NGX_Result Nvngx_FG::D3D12_ReleaseFeature(']
    if 'static bool IsProcessExiting()' in fg:
        fg_methods.insert(0, 'static bool IsProcessExiting()')
    unit = unit.replace('// @FG_METHODS@', '\n'.join(function(fg, name) for name in fg_methods))
    unit = unit.replace('// @CONTEXT_DATA@', without_includes(inputs / 'NVNGX_DLSS.h'))
    unit = unit.replace('// @FEATURE_HANDLE@',
                        function((repo/'OptiScaler/upscalers/IFeature.cpp').read_text(), 'void IFeature::SetHandle(')
                        + '\n' + function((repo/'OptiScaler/upscalers/IFeature_Dx12.cpp').read_text(), 'IFeature_Dx12::~IFeature_Dx12('))
    dx11 = (inputs / 'XeSS_Dx11.cpp').read_text()
    legacy = '\n'.join(function(dx11, 'xess_result_t hk_xessD3D11' + name + '(')
                       for name in ['CreateContext', 'Init', 'GetInitParams', 'Execute'])
    unit = unit.replace('// @LEGACY@', legacy.replace('_handleCounter', 'legacyCounter'))
    unit = unit.replace('// @VK_EXECUTE@', function((inputs/'XeSS_Vulkan.cpp').read_text(), 'xess_result_t hk_xessVKExecute('))
    for api, file in [('DX12','Dx12'), ('DX11','Dx11'), ('VK','Vk')]:
        evaluator = (inputs / ('NVNGX_DLSS_' + file + '.cpp')).read_text()
        begin = evaluator.index('    const auto targetApiName =')
        end = evaluator.index('    state.setInputApiName.reset();', begin) + len('    state.setInputApiName.reset();')
        unit = unit.replace('// @CONSUME_' + api + '@', evaluator[begin:end])
    source, binary = out / 'xess.cpp', out / 'xess'
    source.write_text(unit)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-pthread', '-fno-pie', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I'+str(out),
                    '-I'+str(repo/'external/xess/inc/xess'), '-I'+str(repo/'external/nvngx_dlss_sdk'),
                    str(source), '-o', str(binary)], check=True)
    env = os.environ.copy()
    # LeakSanitizer cannot inspect processes on the ptrace-constrained CPU runner.
    # Native free/ref counts are asserted explicitly and ASan/UBSan remain active.
    env.setdefault('ASAN_OPTIONS', 'detect_leaks=0')
    failed = []
    cases = []
    for name in ['fg-required-hud', 'capability', 'nulls', 'uninitialized', 'release', 'closing', 'recreate',
                 'supplied', 'fallbacks', 'two-contexts', 'contention', 'owners', 'nvfree', 'mixed-api',
                 'resource-flags', 'producer-lifetime', 'collision-fg-first', 'collision-local-first',
                 'borrowed-create-reentry', 'owned-create-publication']:
        r = subprocess.run([str(binary), name], capture_output=True, text=True, env=env, timeout=20)
        print(f'{name}: {r.returncode}', flush=True)
        (out / (name + '.log')).write_text(r.stdout + r.stderr)
        cases.append({'case': name, 'exit_code': r.returncode})
        if r.returncode:
            failed.append(name)
    report = {'passed': not failed, 'cases': cases, 'asan_options': env.get('ASAN_OPTIONS'),
              'compiled_fixture_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'scope': 'Production XeSS inputs, native NGX public routing, FG proxy registry and SDK structures. '
                       'COM, GPU, inner SR execution and vendor SDK calls are modeled.'}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print('failures:', failed)
    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

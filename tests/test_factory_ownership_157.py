#!/usr/bin/env python3
"""Run actual FFX/DLSSG factory lifetime bodies against counted CPU COM boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from test_custom_fg_runtime import block

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        'ffx': 'OptiScaler/inputs/FG/FfxApi_Dx12_FG.cpp',
        'dlssg': 'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp',
        'util': 'OptiScaler/Util.cpp',
        'factory': 'OptiScaler/hooks/DxgiFactory_Hooks.cpp',
    }
    text = {key: (ROOT / path).read_text() for key, path in paths.items()}
    ffx = text['ffx']
    sections = {
        'UTIL': block(text['util'], 'bool Util::CheckForRealObject('),
        'DLSSG_NEW': block(text['dlssg'], 'bool DLSSG_Dx12::CreateSwapchainInternal('),
        'DLSSG_HWND': block(text['dlssg'], 'bool DLSSG_Dx12::CreateSwapchain1Internal('),
        'FFX_DESTROY': block(ffx, 'ffxReturnCode_t ffxDestroyContext_Dx12FG('),
        'RETAIN_SC': block(ffx, 'static bool RetainInputSwapchain('),
        'OWNER_REGISTRY': ffx[ffx.index('using InputSwapchainOwners ='):ffx.index('static bool RetainInputSwapchain(')],
    }
    for key, kind in [('FFX_WRAP', 'WRAP'), ('FFX_NEW', 'NEW'), ('FFX_HWND', 'FOR_HWND')]:
        sections[key] = block(ffx, '    else if (desc->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_' + kind + '_DX12)')
    hook = block(text['factory'], 'void DxgiFactoryHooks::HookToDLSSGFactory(')
    # The exact lifetime prefix runs; platform detour installation is an explicit boundary.
    sections['HOOK_PREFIX'] = hook[:hook.index('    LOG_FUNC();')] + '}\n'
    unit = Path(__file__).with_name('factory_ownership_157.cpp.in').read_text()
    for key, body in sections.items():
        unit = unit.replace('// @' + key + '@', body)
    source = out / 'factory_ownership.cpp'
    source.write_text(unit)
    headers = ROOT / 'external/fsr-sdk-2.4.0-fg-input/api/include'
    groups = {
        'dlssg': ['proxy-new', 'proxy-hwnd', 'plain-new', 'plain-hwnd'],
        'ffx': [prefix + '-' + api for prefix in ('valid-existing', 'valid-new-provider', 'null-provider', 'missing-swapchain', 'no-fg-fallback', 'foreign-window', 'factory-failure') for api in ('new', 'hwnd')],
    }
    records = []
    commands = []
    for group, cases in groups.items():
        binary = out / group
        command = ['c++', '-std=c++20', '-g', '-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(ROOT), '-I' + str(headers)]
        if group == 'dlssg':
            command.append('-DTEST_DLSSG')
        command += [str(source), '-o', str(binary)]
        commands.append(command)
        build = subprocess.run(command, capture_output=True, text=True)
        (out / (group + '-compile.log')).write_text(build.stdout + build.stderr)
        if build.returncode:
            records.append({'case': group + '-compile', 'exit_code': build.returncode, 'output': build.stdout + build.stderr})
            print(build.stderr)
            continue
        for case in cases:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            records.append({'case': case, 'exit_code': result.returncode, 'output': result.stdout + result.stderr})
            print(group, case, result.returncode, (result.stdout + result.stderr).strip())
    report = {
        'cases': records,
        'production_sha256': {paths[key]: hashlib.sha256(body.encode()).hexdigest() for key, body in text.items()},
        'section_sha256': {key: hashlib.sha256(body.encode()).hexdigest() for key, body in sections.items()},
        'compile_commands': commands,
        'windows_executed': False,
        'gpu_executed': False,
        'boundaries': ['counted COM QI/AddRef/Release', 'factory return and provider cleanup sinks', 'detour installation after HookToDLSSGFactory lifetime prefix', 'distinct outer/inner swapchain pointers are valid when provider HWND matches'],
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(any(record['exit_code'] for record in records))


if __name__ == '__main__':
    raise SystemExit(main())

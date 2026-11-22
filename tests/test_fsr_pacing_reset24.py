#!/usr/bin/env python3
"""Replay FSR DX12/Vulkan pacing updates with real adapters and AMD backend setters."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def block(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def define(source, name):
    start = re.search(r'^#define ' + name + r'(?=[ (])', source, re.M).start()
    end = source.index('\n', start)
    while source[end - 1] == '\\':
        end = source.index('\n', end + 1)
    return source[start:end]


def pacing_poll(source, class_name, after_poll):
    dispatch = block(source, f'bool {class_name}::Dispatch()')
    poll_end = dispatch.index('        ConfigureFramePaceTuning();')
    if_start = dispatch.rfind('    if (', 0, poll_end)
    return dispatch[if_start:dispatch.index(after_poll, poll_end)].strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sdk = 'external/FidelityFX-SDK'
    api_include = f'{sdk}/ffx-api/include/ffx_api'
    hashes = {}

    def read(path):
        data = (repo / path).read_bytes()
        hashes[path] = hashlib.sha256(data).hexdigest()
        return data.decode()

    dx = read('OptiScaler/framegen/ffx/FSRFG_Dx12.cpp')
    vk = read('OptiScaler/framegen/ffx/FSRFG_Vk.cpp')
    dx_h = read('OptiScaler/framegen/ffx/FSRFG_Dx12.h')
    vk_h = read('OptiScaler/framegen/ffx/FSRFG_Vk.h')
    vk_driver = read('OptiScaler/fsr4/FSR4DriverProviderVk.h')
    proxy = read('OptiScaler/proxies/FfxApi_Proxy.h')
    menu = read('OptiScaler/menu/menu_common.cpp')
    state = read('OptiScaler/State.h')
    pacing_header_path = 'OptiScaler/framegen/ffx/FsrFramePacingTuning.h'
    pacing_include = ''
    if (repo / pacing_header_path).is_file():
        read(pacing_header_path)
        pacing_include = '#include <framegen/ffx/FsrFramePacingTuning.h>'
    read(f'{api_include}/ffx_api.h')
    read(f'{api_include}/ffx_api_types.h')
    read(f'{api_include}/vk/ffx_api_vk.h')
    dx_api = read(f'{api_include}/dx12/ffx_api_dx12.h')
    sdk_types = read(f'{sdk}/sdk/include/FidelityFX/host/ffx_types.h')

    # FFX API DX12 references Windows types. Compile its relevant declarations
    # verbatim against opaque substitutes. The Vulkan API header builds directly.
    api_declarations = []
    for desc, constant in (
        ('ffxConfigureDescFrameGenerationSwapChainKeyValueDX12',
         'FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_KEYVALUE_DX12'),
        ('ffxCreateContextDescFrameGenerationSwapChainNewDX12',
         'FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_NEW_DX12'),
        ('ffxCreateContextDescFrameGenerationSwapChainForHwndDX12',
         'FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_FOR_HWND_DX12'),
    ):
        api_declarations.extend((define(dx_api, constant), block(dx_api, 'struct ' + desc) + ';'))
    api_declarations.append(block(dx_api, 'enum FfxApiConfigureFrameGenerationSwapChainKeyDX12')
                            .replace('KEY_WAITCALLBACK ', 'KEY_WAITCALLBACK_DX12 ')
                            .replace('KEY_FRAMEPACINGTUNING ', 'KEY_FRAMEPACINGTUNING_DX12 ') + ';')
    api_declarations.extend(define(dx, name) for name in (
        'FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_MAJOR',
        'FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_MINOR',
        'FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_PATCH',
        'FFX_FRAMEGENERATION_SWAPCHAIN_DX12_MAKE_VERSION',
        'FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION',
        'FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_VERSION_DX12',
    ))
    api_declarations.extend((
        block(dx, 'struct ffxCreateContextDescFrameGenerationSwapChainVersionDX12') + ';',
        define(vk_driver, 'FFX_API_CREATE_CONTEXT_DESC_TYPE_FGSWAPCHAIN_VERSION_VK_V2'),
        define(vk_driver, 'FFX_FGSWAPCHAIN_VERSION_VK_V2'),
        block(vk_driver, 'struct ffxCreateContextDescFrameGenerationSwapChainVersionVKV2') + ';',
        block(proxy, 'struct FfxModule') + ';',
    ))

    tuning_type = 'typedef struct FfxSwapchainFramePacingTuning'
    tuning_suffix = ' FfxSwapchainFramePacingTuning;'
    backends = [block(dx, tuning_type) + tuning_suffix, 'namespace Amd {',
                block(sdk_types, tuning_type) + tuning_suffix]
    for api, suffix in (('dx12', 'DX12'), ('vk', 'VK')):
        path = f'{sdk}/sdk/src/backends/{api}/FrameInterpolationSwapchain/FrameInterpolationSwapchain{suffix}'
        sdk_header, sdk_source = read(path + '.h'), read(path + '.cpp')
        fields_begin = re.search(r'^    volatile double\s+safetyMarginInSec', sdk_header, re.M).start()
        fields_end = sdk_header.index('    FfxWaitCallbackFunc', fields_begin)
        backend = 'FrameInterpolationSwapChain' + suffix
        backends.append(f'struct {backend} {{\n    struct {{\n{sdk_header[fields_begin:fields_end]}'
                        '    } presentInfo;\n    void setFramePacingTuning(const FfxSwapchainFramePacingTuning*);\n};')
        backends.append(block(sdk_source, f'void {backend}::setFramePacingTuning('))
    backends.append('} // namespace Amd')

    dx_functions = ('void FSRFG_Dx12::ConfigureFramePaceTuning(', 'bool FSRFG_Dx12::CreateSwapchainInternal(',
                    'bool FSRFG_Dx12::CreateSwapchain1Internal(', 'bool FSRFG_Dx12::ReleaseSwapchain(')
    vk_functions = ('void FSRFG_Vk::ConfigureFramePaceTuning(', 'bool FSRFG_Vk::CreateSwapchain(',
                    'void FSRFG_Vk::ReleaseSwapchainContext(', 'bool FSRFG_Vk::UsesDriver(')
    functions = [block(dx, name) for name in dx_functions] + [block(vk, name) for name in vk_functions]
    dx_poll = pacing_poll(dx, 'FSRFG_Dx12', '    _reprojectionActive')
    vk_poll = pacing_poll(vk, 'FSRFG_Vk', '    auto depth')
    vk_create = block(vk, 'void FSRFG_Vk::CreateContext(')
    vk_fg_setup = vk_create.split('_ffx->Configure(&_fgContext, &fgLogging.header);', 1)[1].rstrip()[:-1].strip()

    def pacing_members(header):
        start = header.index('    ffxContext _swapChainContext')
        return header[start:header.index('    ffxContext _fgContext', start)].rstrip()

    template_path = Path(__file__).with_name('fsr_pacing_reset24.cpp.in')
    template = template_path.read_text()
    source = (template.replace('// @API_DECLARATIONS@', '\n'.join(api_declarations))
              .replace('// @SDK_BACKENDS@', '\n\n'.join(backends))
              .replace('// @PACING_HEADER@', pacing_include)
              .replace('// @LEGACY_PACING_SIGNAL@', next(
                  (line.strip() for line in state.splitlines() if 'bool fsrfgFramePaceTuningChanged =' in line), ''))
              .replace('// @PACING_MENU@', block(menu, 'if (ImGui::TreeNode("Frame Pacing Tuning"))'))
              .replace('// @DX_PACING_MEMBERS@', pacing_members(dx_h))
              .replace('// @VK_PACING_MEMBERS@', pacing_members(vk_h))
              .replace('// @FUNCTIONS@', '\n\n'.join(functions))
              .replace('// @DX_POLL@', dx_poll)
              .replace('// @VK_POLL@', vk_poll)
              .replace('// @VK_FG_SETUP@', vk_fg_setup))
    cpp, binary = out / 'fsr-pacing-reset.cpp', out / 'fsr-pacing-reset'
    cpp.write_text(source)
    command = [
        'g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
        '-fno-pie', '-no-pie', '-I' + str(repo / api_include), '-I' + str(repo / 'external/vulkan/include'),
        '-I' + str(repo / 'OptiScaler'), str(cpp), '-o', str(binary),
    ]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(built.stdout + built.stderr)
    cases = (
        'initial-disabled', 'enabled-apply', 'enabled-change', 'steady-unchanged', 'disable-after-enabled',
        'reenable-after-disable', 'failed-startup-retry', 'failed-apply-retry', 'failed-restore-retry',
        'no-context', 'replacement-disabled', 'replacement-enabled', 'same-address-recreated',
        'unsupported-version', 'unsupported-version-restore',
        'retry-unapplied-edit', 'shared-off', 'new-apply-supersedes-retry',
        'replacement-uses-submitted-settings', 'same-address-stale-ack',
    )
    matrix = [(api, case) for api in ('dx12', 'vulkan') for case in cases]
    matrix.append(('vulkan', 'fg-restart'))
    rows = []
    if built.returncode:
        print(built.stderr)
    else:
        sanitizer_env = {**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0', 'LSAN_OPTIONS': 'detect_leaks=0'}
        for api, case in matrix:
            run = subprocess.run([str(binary), api, case], capture_output=True, text=True, timeout=20,
                                 env=sanitizer_env)
            output = run.stdout + run.stderr
            (out / f'{api}-{case}.log').write_text(output)
            rows.append(dict(api=api, case=case, exit_code=run.returncode, output=output))
            print(f'{api}-{case}: exit={run.returncode}\n{output}', end='', flush=True)

    passed, total = sum(row['exit_code'] == 0 for row in rows), len(matrix)
    report = {
        'source_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip(),
        'source_tree': subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=repo, text=True).strip(),
        'compile_command': command,
        'compile_exit_code': built.returncode,
        'passed': passed,
        'total': total,
        'cases': rows,
        'source_sha256': hashes,
        'fixture_sha256': hashlib.sha256(template_path.read_bytes()).hexdigest(),
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'generated_cpp_sha256': hashlib.sha256(cpp.read_bytes()).hexdigest(),
        'asan_ubsan': True,
        'leak_sanitizer': False,
        'scope': 'Unmodified FSR pacing and swapchain lifecycle bodies, pacing call sites and menu controls, shared '
                 'pacing commands, and AMD setters/defaults. SDK entry points, unrelated graphics, and UI widgets '
                 'are controlled boundaries.',
        'gpu_executed': False,
        'vendor_dll_executed': False,
        'real_game_executed': False,
        'fps_measured': False,
        'input_latency_measured': False,
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'{passed}/{total} passed')
    return int(built.returncode != 0 or passed != total)


if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""Execute exact DX11 bridge final-release bodies with controlled COM/fence/SDK boundaries."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess

CASES = ['interop-quarantines-blit', 'completed', 'removed', 'timeout-retains', 'timeout-then-completed',
         'replacement-provider', 'sdk-release-failure', 'creation-in-progress',
         'creation-publishes-new-chain', 'reentrant-sdk-creation', 'outer-factory-busy',
         'final-image-pending', 'unavailable-fence', 'owner-change-during-wait',
         'host-retirement-during-wait', 'poison-incidental-complete', 'poison-removed',
         'host-stale-selection', 'host-restart-selection', 'retry-generation', 'creation-generation',
         'shared-fg-swapchain']


def block(text, marker):
    start = text.index(marker)
    pos = text.index('{', start)
    depth, end = 1, pos + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = {'bridge': root / 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp',
             'fence': root / 'OptiScaler/misc/GpuFence.h',
             'batch': root / 'OptiScaler/misc/GpuRetirement.h',
             'hooks': root / 'OptiScaler/hooks/FG_Hooks.cpp',
             'factory': root / 'OptiScaler/hooks/DxgiFactory_Hooks.cpp',
             'host_settings': root / 'OptiScaler/framegen/HostFgSwitchSettings.h',
             'header': root / 'OptiScaler/with_dx12/dx11_with_dx12_sc.h'}
    sources = {key: path.read_text() for key, path in paths.items()}
    sections = {name: block(sources['bridge'], marker) for name, marker in [
        ('DESTRUCTOR', 'Dx11wDx12SC::~Dx11wDx12SC()'),
        ('RELEASE', 'ULONG STDMETHODCALLTYPE Dx11wDx12SC::Release()'),
        ('FINISH', 'bool Dx11wDx12SC::_FinishFinalRelease()'),
        ('RETIRE', 'bool Dx11wDx12SC::RetirePendingReleases()'),
        ('BEGIN', 'bool Dx11wDx12SC::BeginFGCreation()'),
        ('END', 'void Dx11wDx12SC::EndFGCreation()'),
        ('WAIT', 'bool Dx11wDx12SC::_WaitForCopyQueueIdle()'),
        ('BACKBUFFERS', 'void Dx11wDx12SC::_ReleaseInteropBackBuffers()'),
        ('INTEROP', 'void Dx11wDx12SC::_ReleaseInteropObjects()')]}
    sections['GLOBALS'] = re.search(r'std::mutex finalReleaseMutex;.*?unsigned fgCreationCount = 0;', sources['bridge'], re.S).group()
    sections['HOST_SAVE'] = block(sources['host_settings'], 'inline bool SaveCommittedSelection(bool applied)')
    sections['FIELDS'] = sources['header'].split('    bool _FinishFinalRelease();', 1)[1].split('    bool _PrepareHostNativeFallback();', 1)[0]
    for name, end in [('HOSTRETIRE', '        auto* fg = state.currentFG;'),
                      ('HOSTCLEANUP', '        // Candidate creation')]:
        marker = '    const auto ' + ('retire' if name == 'HOSTRETIRE' else 'cleanup') + ' = [&] {'
        host = block(sources['bridge'], marker)
        sections[name] = host[host.index('{') + 1:host.index(end)]
    sections['SCOPE'] = block(sources['hooks'], 'struct BridgeFGCreationScope') + ';'
    # These entry fixtures exercise the bridge retirement gate and outer propagation.
    # The XeFG lifecycle fixture exercises window classification and provider admission.
    bridge_gate = '    if (!bridgeRetirement.acquired) return DXGI_ERROR_WAS_STILL_DRAWING;'
    for i, name in enumerate(['CreateSwapChain', 'CreateSwapChainForHwnd']):
        body = block(sources['hooks'], 'HRESULT FGHooks::' + name + '(')
        sections['ENTRY' + str(i)] = body[body.index('{') + 1:body.index(bridge_gate) + len(bridge_gate)]
    for i, name in enumerate(['CreateSwapChain', 'CreateSwapChainForHwnd',
                               'DLSSGCreateSwapChain', 'DLSSGCreateSwapChainForHwnd']):
        body = block(sources['factory'], 'HRESULT DxgiFactoryHooks::' + name + '(')
        fallback = body.index('    if (_skipFGSwapChainCreation || FGSCResult != S_OK)')
        busy = body.rfind('    if (FGSCResult == DXGI_ERROR_WAS_STILL_DRAWING)', 0, fallback)
        # Include the exact outer busy-return and fallback condition; only the
        # original factory/SDK call body is replaced by a counted boundary.
        start = fallback if busy == -1 else busy
        sections['OUTER' + str(i)] = body[start:body.index('{', fallback)]
    sections['GPUFENCE'] = block(sources['fence'], 'namespace GpuFence')
    sections['BATCH'] = block(sources['batch'], 'namespace GpuRetirement')
    unit = Path(__file__).with_name('bridge_final_release_157.cpp.in').read_text()
    for name, section in sections.items():
        # Destructor instrumentation only counts actual production entry, after its opening brace.
        if name == 'DESTRUCTOR':
            section = section.replace('{', '{\n    ++destroyed;', 1)
        unit = unit.replace('// @PRODUCTION_' + name + '@', section)
    cpp = out / 'bridge-final-release.cpp'
    cpp.write_text(unit)
    binary = out / 'bridge-final-release'
    command = ['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(root / 'OptiScaler'), str(cpp), '-o', str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    records = []
    if compiled.returncode == 0:
        for case in CASES:
            run = subprocess.run([str(binary), case], capture_output=True, text=True,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            output = run.stdout + run.stderr
            (out / (case + '.log')).write_text(output)
            records.append({'case': case, 'exit_code': run.returncode, 'output': output})
            print(case, run.returncode, output.strip())
    else:
        print(compiled.stderr)
    report = {
        'passed': compiled.returncode == 0 and len(records) == len(CASES)
                  and all(record['exit_code'] == 0 for record in records),
        'compile_command': command, 'compile_exit_code': compiled.returncode, 'cases': records,
        'production_sections_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sections.items()},
        'source_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sources.items()},
        'production_source_unchanged': all(paths[k].read_text() == v for k, v in sources.items()),
        'windows_executed': False, 'gpu_executed': False, 'sdk_executed': False,
        'instrumentation': ['destructor entry counter'],
        'modeled_boundaries': ['outer factory fallback call body', 'COM AddRef/Release', 'D3D12 completed fence value and Win32 event wait',
                               'SDK context release result', 'host retirement wait callback', 'DeferredRelease readiness dispatch without age gate',
                               'host setting restoration and ini write recording', 'NR source lookup and retirement accounting'],
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())

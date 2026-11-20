#!/usr/bin/env python3
"""Focused CPU regressions for public FFX/FSR3 ownership after rejected FG retirement.

Complete create/destroy bodies and reset/ownership helpers are extracted verbatim.
Existing repository fixtures supply platform descriptors and the external FG sink.
No implementation source is rewritten. --source-snapshot is only for the red proof.
"""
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


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--source-snapshot', type=Path)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    here = Path(__file__).resolve().parent
    sources, sections, fixtures = {}, {}, {}
    def read(path):
        text = (repo / path).read_text()
        sources[path] = sha(text)
        return text
    def fixture_read(name):
        text = (here / name).read_text()
        sources['external-fixture/' + name] = sha(text)
        return text
    def implementation(name):
        path = 'OptiScaler/inputs/FG/' + name
        text = (a.source_snapshot / name).read_text() if a.source_snapshot else read(path)
        sources[path] = sha(text)
        return text
    common = implementation('FfxApi_Dx12_FG.cpp')
    legacy = implementation('FSR3_Dx12_FG.cpp')
    headers = repo / 'external/fsr-sdk-2.4.0-fg-input'
    manifest = json.loads((headers / 'SOURCE.json').read_text())
    for name, entry in manifest['files'].items():
        assert sha((headers / name).read_bytes()) == entry['sha256'], name
    for path in ['OptiScaler/inputs/FG/FGInputContextTokens.h', 'OptiScaler/inputs/FG/FfxApi_Dx12_FG.h']:
        read(path)

    # Reuse the existing boundary declarations without importing its unrelated tests.
    ffx, ffx_cases = fixture_read('test_daniel_capi_ffx_cases.cpp.in').split('// @CASES@', 1)
    ffx = ffx.replace('void DestroyFGContext(){contextReady=false;++destroys;}',
        'bool retireAllowed=true; int retireAttempts=0; '
        'bool TryDestroyFGContext(){++retireAttempts;if(!retireAllowed)return false;'
        'contextReady=false;++destroys;return true;}'
        'void DestroyFGContext(){(void)TryDestroyFGContext();}')
    ffx = ffx.replace('void ReleaseBuffers(){}', 'int inputReleaseCalls=0;void ReleaseBuffers(){++inputReleaseCalls;}')
    ffx_parts = {
        'OWNER_REGISTRY': common[common.index('// Each FFX swapchain context'):common.index('static bool RetainInputSwapchain(')],
        'RETAIN_SC': block(common, 'static bool RetainInputSwapchain('),
        'OWN': block(common, 'bool IsFfxInputContext('),
        'VALIDATE': block(common, 'static ffxReturnCode_t ValidateInputContext('),
        'RESET': block(common, 'static void ResetFrameGenerationInput('),
    }
    for name, source in ffx_parts.items():
        ffx = ffx.replace('// @' + name + '@', source)
        sections['ffx/' + name] = sha(source)
    ffx = re.sub(r'// @\w+@', '', ffx)
    for name, signature in [('CREATE', 'ffxReturnCode_t ffxCreateContext_Dx12FG('), ('DESTROY', 'ffxReturnCode_t ffxDestroyContext_Dx12FG(')]:
        source = block(common, signature)
        ffx += '\n' + source
        sections['ffx/' + name] = sha(source)
    ffx += ffx_cases
    fixtures['ffx'] = ffx

    fsr, fsr_cases = fixture_read('test_daniel_capi_fsr3_cases.cpp.in').split('// @CASES@', 1)
    fsr = fsr.replace('void DestroyFGContext(){context=false;active=false;resources.clear();++destroys;}',
        'bool retireAllowed=true;int retireAttempts=0;'
        'bool TryDestroyFGContext(){++retireAttempts;if(!retireAllowed)return false;'
        'context=false;active=false;resources.clear();++destroys;return true;}'
        'void DestroyFGContext(){(void)TryDestroyFGContext();}')
    public = read('OptiScaler/include/fsr3/ffx_fsr3.h')
    interp = read('OptiScaler/include/fsr3/ffx_frameinterpolation.h')
    declarations = []
    for path, macro in [('ffx_types.h','FFX_SDK_DEFAULT_CONTEXT_SIZE'),('ffx_fsr3upscaler.h','FFX_FSR3UPSCALER_CONTEXT_SIZE'),('ffx_opticalflow.h','FFX_OPTICALFLOW_CONTEXT_SIZE')]:
        declarations.append(re.search(r'^#define ' + macro + '.*$', read('OptiScaler/include/fsr3/' + path), re.M)[0])
    declarations.extend([re.search(r'^#define FFX_FRAMEINTERPOLATION_CONTEXT_SIZE.*$', interp, re.M)[0], block(public, 'typedef struct FfxFsr3Context\n') + ' FfxFsr3Context;', block(interp, 'typedef struct FfxFrameInterpolationContext\n') + ' FfxFrameInterpolationContext;'])
    fsr = fsr.replace('// @PUBLIC@', '\n'.join(declarations))
    for name, signature in [('RELEASE','static void ReleaseBuffers()'), ('CURRENT','static bool IsCurrentInterpolationContext('), ('RESET','static void ResetInterpolationInput()'), ('CREATE','hkffxFrameInterpolationContextCreate('), ('DESTROY','static Fsr3::FfxErrorCode hkffxFrameInterpolationContextDestroy(')]:
        source = block(legacy, signature)
        if name == 'CREATE':
            source = 'static Fsr3::FfxErrorCode\n' + source
        fsr += '\n' + source
        sections['fsr3/' + name] = sha(source)
    fsr += fsr_cases
    fixtures['fsr3'] = fsr

    cases=['ffx/destroy-rejection-retry','ffx/replacement-rejection-retry','ffx/replacement-success-stale-owner','fsr3/destroy-rejection-retry','fsr3/replacement-rejection-retry','fsr3/replacement-success-stale-owner']
    records, builds = [], []
    for adapter, fixture in fixtures.items():
        unit, binary = out / (adapter + '.cpp'), out / adapter
        unit.write_text(fixture)
        command = ['c++','-std=c++20','-g','-O1','-fno-omit-frame-pointer','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(repo),'-I'+str(headers/'api/include'),'-I'+str(headers/'framegeneration/include'),str(unit),'-o',str(binary)]
        result = subprocess.run(command, capture_output=True, text=True)
        (out / (adapter + '-compile.log')).write_text(result.stdout + result.stderr)
        builds.append({'adapter':adapter,'command':command,'exit_code':result.returncode,'generated_unit_sha256':sha(fixture)})
        if result.returncode:
            print(result.stderr)
            continue
        for full_case in cases:
            if not full_case.startswith(adapter+'/'):continue
            case=full_case.split('/',1)[1]
            result = subprocess.run([str(binary),case], capture_output=True, text=True, env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            record = {'case':adapter+'/'+case,'exit_code':result.returncode,'output':result.stdout+result.stderr}
            records.append(record)
            print(record['case'],result.returncode,record['output'].strip())
    report = {'compile_exit_code':next((x['exit_code'] for x in builds if x['exit_code']),0),'production_sha256':sources,'real_host_executed':False,'cases':records,'builds':builds,'source_sha256':sources,'production_sections_sha256':sections,'official_header_manifest_sha256':sha((headers/'SOURCE.json').read_bytes()),'source_snapshot':str(a.source_snapshot) if a.source_snapshot else None,'windows_executed':False,'gpu_executed':False,'boundaries':['FG backend retirement sink: rejected destroy retains backend ownership; TryDestroyFGContext reports the result; legacy void wrapper discards it','DX12 device/resource/COM types from existing repository fixtures','FFX buffer release counter; FSR3 DeferredRelease collector from existing fixture'],'actual_production':['entire common FFX create/destroy functions','actual FGInputContextTokens.h','common FFX reset/validation/ownership helpers','entire FSR3 interpolation create/destroy functions','FSR3 generation validation, input reset and ReleaseBuffers'],'limitations':['CPU adapter contract only; does not execute DLSSG or Daniel SDK internals','does not execute Windows, GPU work, SDK off or native external callbacks']}
    (out / 'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(len(records)!=6 or any(x['exit_code'] for x in records+builds))


if __name__ == '__main__':
    raise SystemExit(main())

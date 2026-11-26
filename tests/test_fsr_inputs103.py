#!/usr/bin/env python3
"""Actual FSR Configure/callback input boundaries, actual ledger, CPU API doubles."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def function(text, signature):
    first = text.index(signature)
    end = text.index('{', first) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[first:end]


p = argparse.ArgumentParser()
p.add_argument('--out', required=True, type=Path)
a = p.parse_args()
root = Path(__file__).resolve().parents[1]
a.out.mkdir(parents=True, exist_ok=True)
cpp_path = root / 'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp'
header_path = root / 'OptiScaler/framegen/ffx/FSRFG_Dx12.h'
source = cpp_path.read_text()
header = header_path.read_text()
life = root / 'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h'
life_text = life.read_text()
shim = a.out / 'shims/framegen/lifecycle/FrameLifecycleDx12.h'
shim.parent.mkdir(parents=True, exist_ok=True)
fake = (root/'tests/frame_lifecycle_dx12_fake.h').read_text().replace(
    'struct ID3D12CommandQueue:IUnknown\n{',
    'struct ID3D12CommandQueue:IUnknown\n{\n    bool failWait=false;unsigned waits=0;ID3D12Fence* waited=nullptr;UINT64 waitedValue=0;\n    HRESULT Wait(ID3D12Fence* f,UINT64 value){++waits;waited=f;waitedValue=value;return failWait?E_FAIL:S_OK;}')
(a.out/'fake.h').write_text(fake)
shim.write_text('#pragma once\n#include "'+str(a.out/'fake.h')+'"\n' + life_text[life_text.index('namespace FrameLifecycle::Dx12'):])
book = root / 'OptiScaler/framegen/ffx/FSRInputUses103.h'
fixture = (root / 'tests/fsr_inputs103.cpp.in').read_text()
if book.exists():
    fixture = fixture.replace('// @book@', '#include "framegen/ffx/FSRInputUses103.h"\n#define FSR_INPUTS103 1')
    bodies = '\n'.join(function(source, signature) for signature in [
        'ffxReturnCode_t FSRFG_Dx12::ConfigureInputs103(', 'bool FSRFG_Dx12::BindInputCallback103(',
        'bool FSRFG_Dx12::OrderPrepareForPresent103(', 'void FSRFG_Dx12::DestroyFGContext(',
        'void FSRFG_Dx12::Activate(', 'void FSRFG_Dx12::Deactivate(', 'bool FSRFG_Dx12::OrderInputsForPrepare103('])
    # The exact production admission branch before native SDK Prepare. The
    # following SDK dispatch is a counter boundary; actual owned-list methods
    # and native Execute are exercised in test_fsr_owned_slots103.
    dispatch = function(source, 'bool FSRFG_Dx12::Dispatch(')
    gate = function(dispatch, 'if (!OrderInputsForPrepare103(inputs, fIndex))')
    bodies += '\nbool FSRFG_Dx12::PrepareGate103(std::shared_ptr<InputFrame103> inputs){int fIndex=0;'+gate+'++sdkPrepares;return true;}\n'
else:
    # Execute the original unmodified native Configure call at the same boundary.
    call = 'FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header)'
    assert call in function(source, 'bool FSRFG_Dx12::Dispatch(')
    bodies = 'ffxReturnCode_t FSRFG_Dx12::ConfigureInputs103(std::shared_ptr<InputFrame103>,ffxConfigureDescFrameGeneration& fgConfig){return '+call+';}\n'
    callback = function(source, 'ffxReturnCode_t FSRFG_Dx12::DispatchCallback(')
    assert 'const int fIndex = params->frameID % BUFFER_COUNT;' in callback
    bodies += 'bool FSRFG_Dx12::BindInputCallback103(ffxDispatchDescFrameGeneration*,std::shared_ptr<InputFrame103>& output){output=_configuredInputs103;return true;}\n'
fixture = fixture.replace('// @bodies@', bodies)
cpp = a.out / 'inputs.cpp'
exe = a.out / 'inputs'
cpp.write_text(fixture)
cases = ['held-before-configure', 'callback-recording', 'callback-wrong-frame', 'callback-wrong-generation',
         'callback-unobserved', 'callback-duplicate', 'configure-failure', 'no-callback-progress',
         'callback-progress', 'context-closure', 'failed-context-closure', 'producer-unsubmitted',
         'producer-other-queue', 'producer-complete', 'callback-operation-busy', 'context-reinit-progress',
         'activate-overwrite', 'deactivate-overwrite', 'prepare-same-queue', 'prepare-other-queue',
         'prepare-wait-failure', 'prepare-unknown', 'prepare-removed', 'closed-marker-retry',
         'inputs-same-queue', 'inputs-other-queue', 'inputs-complete', 'inputs-unsubmitted',
         'inputs-wait-failure', 'inputs-replay', 'inputs-removed']
commands = [('compile', ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                         '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread',
                         '-I'+str(a.out/'shims'), '-I'+str(root), '-I'+str(root/'OptiScaler'), str(cpp), '-o', str(exe)])]
commands += [(name, [str(exe), name]) for name in cases]
results = []
for name, command in commands:
    run = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=30)
    (a.out/(name+'.log')).write_text(run.stdout+run.stderr)
    print(name, run.returncode, run.stdout+run.stderr, end='\n')
    results.append({'name': name, 'command': command, 'exit_code': run.returncode})
    if name == 'compile' and run.returncode:
        break
paths = [cpp_path, header_path, life, root/'OptiScaler/framegen/lifecycle/GpuUseTracker103.inc']
if book.exists():
    paths.append(book)
report = {'passed': len(results)==len(commands) and all(item['exit_code']==0 for item in results),
          'cases': len(cases), 'scope': 'Actual FSR input methods and bounded ledger, CPU SDK/COM/fence boundaries; no physical GPU execution.',
          'source_sha256': {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
          'results': results}
(a.out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
raise SystemExit(not report['passed'])

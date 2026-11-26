#!/usr/bin/env python3
"""Run the production Daniel native swapchain adapter with explicit COM/Win32 doubles.

Real production .cpp executes under ASan/UBSan. Windows page protection/vtable
CAS, native-wrapper unwrapping, host-caller identification, NeuralHub and GPU
execution remain explicit external boundaries. The real live NR
selector and native factory binding helper are executed, not reimplemented.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

CASES = ["nr-only-direct", "nr-only-factory", "nr-only-factory-unwrapped", "nr-only-retry",
         "nr-only-foreign-caller", "nr-only-failed-host", "nr-only-wrong-device", "nr-only-non-direct",
         "nr-only-lifetime", "nr-off", "nr-pending-daniel", "nr-pending-away", "late-host-off", "late-host-mochi",
         "direct-binding", "selection", "pending-away", "pending-daniel", "foreign-routing", "wrong-device", "canonical-device",
         "non-direct", "null-and-nonqueue", "per-chain-lifetime", "multiple-vtables", "private-data-failure",
         "private-data-read-failure", "private-data-foreign-interface", "private-data-size", "private-data-null",
         "query-failure", "uncommitted-page", "guarded-page", "executable-page", "protect-failure",
         "restore-failure", "restore-foreign-race", "restore-recovery", "third-party-cas", "partial-attachment", "copied-hook", "alias-vtables",
         "no-thread-suspend", "nested-install", "concurrent-install", "capacity", "rebind",
         "resize-failed", "resize-explicit", "resize-implicit", "resize-clear-failed", "resize-read-failed",
         "resize-double-failure", "unsafe-during-query",
         "no-resize-interface", "resize2381-same", "resize2381-canonical-queue", "resize2381-canonical-device",
         "resize2381-heterogeneous", "resize2381-null", "resize2381-nonqueue", "resize2381-compute",
         "resize2381-wrong-device", "resize2381-zero-count", "resize2381-no-count",
         "resize2381-metadata-success", "resize2381-metadata-failure", "resize2381-native-nested",
         "resize2381-array-mutated", "wrapper2381-success", "wrapper2381-failed", "wrapper2381-heterogeneous",
         "wrapper2381-metadata-success", "wrapper2381-metadata-failure", "wrapper2381-release-callback",
         "wrapper2381-workaround", "pending2381-success", "pending2381-failed",
         "pending2381-installed-during-native", "pending2381-retry-callback"]
CASES += [f'oom-{mode}-{index}' for mode, count in
          [('resize', 6), ('failed', 2), ('unbound', 8), ('bind', 4), ('rebind', 4), ('retry', 3), ('cancel', 1)]
          for index in range(count)]

def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        if source[end] == '{':
            depth += 1
        elif source[end] == '}':
            depth -= 1
        end += 1
    return source[start:end]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--case', action='append', choices=CASES)
    parser.add_argument('--compiler', default=os.environ.get('CXX', 'c++'))
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    production = root/'OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp'
    header = production.with_suffix('.h')
    if not production.exists() or not header.exists():
        message = 'FAIL: native swapchain Daniel queue association is not implemented'
        (out/'red.log').write_text(message+'\n')
        print(message)
        return 1
    body = re.sub(r'^\s*#include[^\n]*\n', '', production.read_text(), flags=re.M)
    selector = root/'OptiScaler/dlssnr/backend/Selector.cpp'
    selector_body = re.sub(r'^\s*#include[^\n]*\n', '', selector.read_text(), flags=re.M)
    factory = root/'OptiScaler/hooks/DxgiFactory_Hooks.cpp'
    factory_body = function(factory.read_text(), 'static void BindDanielNativeResult(')
    wrapper = root/'OptiScaler/wrapped/wrapped_swapchain.cpp'
    resize = function(wrapper.read_text(), 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(')
    start = resize.find('    DanielSwapchainInterop::ResizeReceipt queueReceipt;')
    if start < 0: start = resize.index('    auto resize = [&]()')
    resize = resize[start:resize.index('    if (SUCCEEDED(result))',start)]
    fixture = root/'tests/daniel_swapchain_interop.cpp.in'
    source = out/'daniel_swapchain_interop.cpp'
    source.write_text('#include "fg_lifecycle_boundary103.h"\n'+fixture.read_text().replace('// @PRODUCTION@', body)
                      .replace('// @SELECTOR@', selector_body).replace('// @FACTORY_BIND@', factory_body)
                      .replace('// @WRAPPER_RESIZE@', resize))
    binary = out/'daniel_swapchain_interop'
    command = [args.compiler, '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
               '-fno-pie', '-no-pie', '-pthread', '-I'+str(root/'tests'), str(source), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    records = []
    if build.returncode:
        print(build.stderr)
    else:
        for case in args.case or CASES:
            run = subprocess.run([str(binary),case],capture_output=True,text=True,
                                 env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'},timeout=20)
            (out/(case+'.log')).write_text(run.stdout+run.stderr)
            records.append(dict(case=case,exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr))
            print(case,'exit='+str(run.returncode),run.stdout.strip(),run.stderr.strip(),flush=True)
    inputs = [production, header, selector, selector.with_suffix('.h'), selector.with_name('Kind.h'), factory, wrapper,
              fixture, root/'tests/daniel_swapchain_interop_win32_fake.h', Path(__file__).resolve()]
    report = dict(compile_command=command,compile_exit_code=build.returncode,cases=records,
                  production_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs[:7]},
                  input_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                  boundaries='Full production Interop.cpp, Selector.cpp, factory BindDanielNativeResult and the wrapper native-resize/publication statements; fake native COM, Windows VirtualQuery/VirtualProtect/atomic vtable CAS, wrapper idle-reference owner, borrowed native unwrapping and host module/caller identification. NrReady remains false for first-swapchain cases.',
                  windows_executed=False,real_host_executed=False,gpu_executed=False,
                  sanitizers=['AddressSanitizer','UndefinedBehaviorSanitizer'])
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(build.returncode) or any(r['exit_code'] for r in records))

if __name__ == '__main__':
    raise SystemExit(main())

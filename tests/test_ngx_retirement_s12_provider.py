#!/usr/bin/env python3
"""Validate the actual Daniel session/provider shutdown preflight and recheck."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
from test_daniel_pending_retirement import function


def strip_includes(source):
    return re.sub(r'^\s*#(?:include|pragma once).*$', '', source, flags=re.M)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ngx = repo/'OptiScaler/framegen/nvngx'
    boundary = (repo/'tests/daniel_ngx_bridge.cpp.in').read_text().split('void CheckNoDependentCalls')[0]
    boundary = boundary.replace('struct ID3D12Device { int identity = 1; };', '''struct ID3D12Device {
        int identity=1,references=1;
        unsigned long AddRef(){return ++references;}
        unsigned long Release(){return --references;}
    };''')
    boundary = re.sub(r'Check\(app == h.expectedAppId[\s\S]*?"public core Init argument order/identity changed"\);',
        '''Check(app==h.expectedAppId && path && std::wstring(path)==h.expectedPath && device==&h.device &&
                 info && version==h.expectedVersion,"public Init arguments changed");''', boundary)
    # Supply the shared runtime prefix's diagnostic sink without changing the
    # provider/session validation bodies or their shutdown assertions.
    boundary += '\nstatic thread_local std::vector<std::string> diagnosticEvents;\n'
    runtime = (repo/'tests/daniel_game_flow.cpp.in').read_text().split('// @PRODUCTION@')[0]
    runtime = runtime.replace('struct Nvngx_FG {', '''class IFGNvngx;
struct State {FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;
    static State& Instance(){static State s;return s;}};
struct Nvngx_FG {
    static inline std::unique_ptr<IFGNvngx> _provider;
    static inline std::mutex _providerMutex;
    static Result D3D12_ValidateDanielShutdown(ID3D12Device*,const void** = nullptr);
''')
    production = '\n'.join(strip_includes((ngx/name).read_text()) for name in
                           ['IFGNvngx.h', 'Nvngx_Daniel.h', 'Nvngx_Daniel.cpp'])
    production += '\n'+function((ngx/'Nvngx_FG.cpp').read_text(),
                                 'NVSDK_NGX_Result Nvngx_FG::D3D12_ValidateDanielShutdown(')
    unit = out/'provider_validation.cpp'
    unit.write_text(boundary+runtime+production+'\n'+
                    (repo/'tests/test_ngx_retirement_s12_provider.cpp.in').read_text())
    binary = out/'provider_validation'
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
               '-I'+str(repo/'OptiScaler'), '-I'+str(repo/'external/nvngx_dlss_sdk'),
               str(unit), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    cases = ['session-read-only', 'session-wrong-device', 'session-live-handle', 'session-revalidation',
             'session-terminal-success', 'session-terminal-failure', 'provider-unstarted',
             'provider-pending-init', 'provider-live-handle', 'provider-terminal-success',
             'provider-terminal-failure']
    records = []
    if built.returncode:
        print(built.stderr)
    else:
        for name in cases:
            run = subprocess.run([str(binary), name], capture_output=True, text=True, timeout=15,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            row = dict(case=name, exit_code=run.returncode, output=run.stdout+run.stderr)
            records.append(row)
            (out/(name+'.log')).write_text(row['output'])
            print(name, run.returncode, row['output'].strip(), flush=True)
    paths = [ngx/name for name in ['DanielProviderSession.h', 'DanielNgxBridge.h', 'DanielInitRequest.h',
                                  'IFGNvngx.h', 'Nvngx_Daniel.h', 'Nvngx_Daniel.cpp', 'Nvngx_FG.cpp']]
    report = dict(compile_exit_code=built.returncode, command=command, cases=records,
                  production_sha256={str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                  windows_executed=False, gpu_executed=False, real_host_executed=False,
                  scope='Actual DanielProviderSession, full Nvngx_Daniel and Nvngx_FG validation method. '
                        'Host export/COM/runtime boundaries injected. Validation is not a reservation; '
                        'Create between validation and Shutdown exercises the actual locked recheck.')
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in records))


if __name__ == '__main__':
    raise SystemExit(main())

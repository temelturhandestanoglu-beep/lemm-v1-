#!/usr/bin/env python3
"""Compile the real Windows Daniel provider/base/session/bridge with fake Runtime/COM/NGX.

Counts are simulation packets and source-frame inputs, never measured FPS or GPU frames.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

CASES=['cold-capability-thread','pending-populate','pending-create','pending-scratch','pending-deep-copy','pending-device-released','opaque-pending-rejected',
       'shutdown-before-bootstrap','requirements-after-cancel','pending-wrong-device-shutdown','shutdown-during-wait','complete-during-wait','concurrent-pending-boundaries','pending-null-info','invalid-pathlist','init-ext','different-device-retry','failed-shutdown-terminal','device-after-capability-failure','read-only-accessors','sticky-evaluate-failure','game-flow-6000','unsupported-vulkan']
CASES += ['diagnostic-pending','diagnostic-nr-only','diagnostic-missing-export','diagnostic-init-failure',
          'diagnostic-capability-query','diagnostic-capability-cleanup','diagnostic-capacity-absent',
          'diagnostic-gpu-ordering','diagnostic-native-boundaries','diagnostic-churn-bounded']

def strip_includes(text):
    return re.sub(r'^\s*#(?:include|pragma once).*$', '', text, flags=re.M)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    boundary=(repo/'tests/daniel_ngx_bridge.cpp.in').read_text().split('void CheckNoDependentCalls')[0]
    boundary=boundary.replace('struct ID3D12Device { int identity = 1; };', '''struct ID3D12Device {
        int identity=1,references=1,retains=0;
        unsigned long AddRef(){CheckAlive();++retains;return ++references;}
        unsigned long Release(){CheckAlive();return --references;}
        void CheckAlive()const {if(references<=0)throw std::runtime_error("device COM lifetime ended before native call");}
    };''')
    boundary=re.sub(r'Check\(app == h.expectedAppId[\s\S]*?"public core Init argument order/identity changed"\);', '''Check(app==h.expectedAppId && path && std::wstring(path)==h.expectedPath && device==&h.device && version==h.expectedVersion,"Init scalar/data path changed");
        device->CheckAlive(); Check(device->retains>0,"device was not retained before native Init");
        Check(bool(info)==bool(expectedHasInfo),"common info null semantics changed");
        if(info){
            Check(info->InternalData==h.commonInfo.InternalData,"opaque InternalData changed");
            Check(info->PathListInfo.Length==h.commonInfo.PathListInfo.Length,"path count changed");
            for(unsigned i=0;i<info->PathListInfo.Length;++i)
                Check(std::wstring(info->PathListInfo.Path[i])==h.commonInfo.PathListInfo.Path[i],"deferred pathlist backing was borrowed");
        }''',boundary)
    boundary=boundary.replace('struct FakeHost\n{','static bool expectedHasInfo=true;\nstruct FakeHost\n{')
    boundary=boundary.replace('struct FakeHost\n{','static std::vector<std::string> diagnosticEvents;\nstruct FakeHost\n{')
    boundary=boundary.replace('calls.emplace_back(name);','calls.emplace_back(name); diagnosticEvents.emplace_back(std::string("HOST:")+name);')
    boundary=boundary.replace('Check(device == &h.device, "Shutdown1 did not use the initialized device");','Check(device == &h.device, "Shutdown1 did not use the initialized device"); device->CheckAlive();')
    production='\n'.join([strip_includes((repo/'OptiScaler/framegen/nvngx/IFGNvngx.h').read_text()),
                           strip_includes((repo/'OptiScaler/framegen/nvngx/Nvngx_Daniel.h').read_text()),
                           strip_includes((repo/'OptiScaler/framegen/nvngx/Nvngx_Daniel.cpp').read_text())])
    source=out/'daniel_game_flow.cpp'
    fixture=(repo/'tests/daniel_game_flow.cpp.in').read_text()
    source.write_text(boundary+fixture.replace('// @PRODUCTION@',production))
    binary=out/'daniel_game_flow'
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
             '-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/nvngx_dlss_sdk'),str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    records=[]
    if compiled.returncode: print(compiled.stderr)
    else:
        for case in CASES:
            r=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=30,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            records.append(dict(case=case,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr));(out/(case+'.log')).write_text(r.stdout+r.stderr)
            print(case,r.returncode,r.stdout.strip(),r.stderr.strip(),flush=True)
    hashes={}
    for name in ['IFGNvngx.h','Nvngx_Daniel.h','Nvngx_Daniel.cpp','DanielInitRequest.h','DanielProviderSession.h','DanielNgxBridge.h','DanielFgCapabilityPolicy.h','DanielEvaluationHealth.h']:
        path=repo/'OptiScaler/framegen/nvngx'/name
        hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
    (out/'results.json').write_text(json.dumps(dict(command=command,compile_exit_code=compiled.returncode,cases=records,
        production_sha256=hashes,windows_executed=False,gpu_executed=False,real_host_executed=False,
        counts_are='simulation input frames/API packets, not measured FPS/generated or displayed GPU frames',
        boundaries='Real complete provider cpp/header, IFGNvngx class, session/bridge/capability policy; fake Runtime, exported NGX functions, graphics objects and COM reference boundary.'),indent=2)+'\n')
    return int(bool(compiled.returncode) or any(r['exit_code'] for r in records))
if __name__=='__main__':raise SystemExit(main())

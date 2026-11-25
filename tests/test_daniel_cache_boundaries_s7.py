#!/usr/bin/env python3
"""Run actual proxy binding, game-hook and D3D12 lifetime bodies.
SDK/OS/config/resource boundaries are doubles. The real mutation-clock header is
fixture support for an old --repo baseline, whose bodies do not invalidate it.
"""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
from test_daniel_options_cache_s7 import body

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 root=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 sanitizer_options=os.environ.get('ASAN_OPTIONS','detect_leaks=1')
 fixture_root=Path(__file__).resolve().parents[1]
 files=['OptiScaler/proxies/Streamline_Proxy.h','OptiScaler/hooks/Streamline_Hooks.cpp','OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp']
 proxy,hook,dx=[(root/f).read_text() for f in files]
 code=Path(__file__).with_suffix('.cpp.in').read_text()
 mutex=(root/'OptiScaler/OwnedMutex.h').read_text()
 code=code.replace('struct DLSSG_Dx12{','#include <shared_mutex>\n'+mutex[mutex.index('class OwnedMutex'):]+'\nstruct DLSSG_Dx12{')
 dx_header=(root/'OptiScaler/framegen/dlssg/DLSSG_Dx12.h').read_text()
 if 'enum class GuidePresentState' in dx_header:
  publication=dx_header[dx_header.index('    enum class GuidePresentState'):dx_header.index('    uint32_t _guideHoldSince')]
  code=code.replace('// @GUIDE_PUBLICATION@',publication)
 for name,text,sig in [('BIND',proxy,'    static bool BindActiveFeatures()'),('DEVICE',proxy,'    static sl::Result SetD3DDeviceAndBind('),('HOOK',hook,'sl::Result StreamlineHooks::hkslDLSSGSetOptions('),('CREATE',dx,'void DLSSG_Dx12::CreateContext('),('RELEASE',dx,'void DLSSG_Dx12::ReleaseObjects('),('FREE',dx,'bool DLSSG_Dx12::FreeForHostSwitch(')]:
  extracted=body(text,sig)
  if name=='RELEASE' and 'bool DLSSG_Dx12::TryReleaseObjects(' in dx:
   extracted+='\n'+body(dx,'bool DLSSG_Dx12::TryReleaseObjects(')
  if name=='FREE' and 'bool DLSSG_Dx12::FreeGuideResources(' in dx:
   extracted+='\n'+body(dx,'bool DLSSG_Dx12::FreeGuideResources(')
  code=code.replace('// @'+name+'@',extracted)
 source=out/'boundaries.cpp';source.write_text(code);binary=out/'boundaries'
 cmd=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-class-memaccess','-Wno-unused-parameter','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread','-I'+str(fixture_root/'OptiScaler'),'-I'+str(root/'external/streamline'),str(source),'-o',str(binary)]
 build=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
 cases=['clock-success','clock-nested','clock-overlap','clock-invalidate','clock-exception','bind-ok','bind-required-fail','bind-optional-fail','device-ok','device-fail','device-not-requested','device-bind-fail','device-throw','hook-ok','hook-missing','hook-failure','hook-early-off','hook-override','context-create','context-existing','release-ok','release-held','free-ok','free-fail']
 rows=[]
 if build.returncode:print(build.stderr)
 else:
  for case in cases:
   result=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,env={**os.environ,'ASAN_OPTIONS':sanitizer_options})
   row={'case':case,'exit_code':result.returncode,'output':result.stdout+result.stderr};rows.append(row);(out/(case+'.log')).write_text(row['output']);print(('PASS ' if result.returncode==0 else 'FAIL ')+case+' '+row['output'].strip())
 report={'compile_exit_code':build.returncode,'command':cmd,'asan_options':sanitizer_options,'total':len(cases),'passed':sum(x['exit_code']==0 for x in rows),'cases':rows,'production_sha256':{f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in files},'clock_header_sha256':hashlib.sha256((fixture_root/'OptiScaler/framegen/dlssg/DanielOptionsCache.h').read_bytes()).hexdigest(),'scope':__doc__,'windows_executed':False,'gpu_executed':False}
 (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(build.returncode!=0 or len(rows)!=len(cases) or any(x['exit_code'] for x in rows))
if __name__=='__main__':raise SystemExit(main())

#!/usr/bin/env python3
"""CPU fence authority/ABI/correlation plus actual GetInfo and existing software-Vulkan timing regressions."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
rows=[]
def run(name,command,env=None):
    r=subprocess.run(list(map(str,command)),cwd=root,capture_output=True,text=True,env=env)
    (out/(name+'.log')).write_text(r.stdout+r.stderr)
    rows.append({'name':name,'command':list(map(str,command)),'exit_code':r.returncode})
    print(name,r.returncode,(r.stdout+r.stderr)[-2500:],flush=True)
    return r.returncode==0
binary=out/'completion'
commands=[('compile',['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-pthread',root/'tests/nr_completion_155.cpp','-o',binary],None),
          ('run',[binary],None),
          ('getinfo-submit-tail',[sys.executable,'tests/test_mochizuki_fast_status.py'],dict(os.environ,H025_FAST_TEST_OUT=str(out/'getinfo-fixtures'))),
          ('frame-diagnostics',[sys.executable,'tests/test_nr_frame_diagnostics.py','--out',out/'frames'],None),
          ('timing-regressions',[sys.executable,'tests/test_nr_stage_timing_140.py','--out',out/'timing'],None)]
for name,command,env in commands:
    if not run(name,command,env):break
sources=['OptiScaler/dlssnr/backend/mochizuki_runtime/'+n for n in ('MochizukiNrControls.h','MochizukiInfoBytes.h','MochizukiCompletion.h','MochizukiNrRuntime.cpp')]
sources+=['OptiScaler/diagnostics/NrFrameDiagnostics.h','OptiScaler/diagnostics/NrCompletionLedger.h','OptiScaler/dlssnr/amd/AmdBridge.cpp','tests/nr_completion_155.cpp','tests/test_nr_completion_155.py','tests/test_mochizuki_fast_status.py','tests/nr_stage_timing_abi_140.cpp']
(out/'results.json').write_text(json.dumps({'commands':rows,'sources':{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in sources},
 'portable_cpu_tested':True,'physical_gpu_executed':False,'windows_executed':False,
 'note':'timing-regressions uses synthetic SwiftShader Vulkan workload; no model or game executes'},indent=2)+'\n')
raise SystemExit(any(r['exit_code'] for r in rows))

#!/usr/bin/env python3
"""Production timing state/ABI/query resource fixtures plus actual software Vulkan timestamps.
No model or shipping Stage shader is executed; Vulkan workload is a buffer fill.
"""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
 p.add_argument('--icd',default=os.environ.get('LEMMYLEVNI_TEST_VK_ICD','/usr/lib/chromium/vk_swiftshader_icd.json'));a=p.parse_args()
 out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);rows=[]
 def run(name,cmd,env=None):
  r=subprocess.run(list(map(str,cmd)),cwd=ROOT,env=env,capture_output=True,text=True)
  (out/(name+'.log')).write_text(r.stdout+r.stderr)
  rows.append(dict(name=name,command=list(map(str,cmd)),status=r.returncode,log=str(out/(name+'.log'))))
  (out/'results.json').write_text(json.dumps(dict(commands=rows,icd=a.icd,scope='production helpers and synthetic software Vulkan timestamp intervals; no model/shipping Stage/game/hardware latency proof'),indent=2))
  print(name,r.returncode,flush=True)
  if r.returncode:raise SystemExit(r.stdout+r.stderr)
 for name in ['nr_stage_timing_140','nr_stage_timing_abi_140','nr_stage_timing_optional_140','nr_stage_timing_vulkan_140']:
  exe=out/name;cmd=[os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-Iexternal/vulkan/include',f'tests/{name}.cpp','-o',exe]
  if 'vulkan' in name:cmd.append('-Wl,-l:libvulkan.so.1')
  run(name+'-build',cmd);env=os.environ.copy();env['VK_ICD_FILENAMES']=a.icd;run(name,[exe],env)
 run('production-placement-ui',[sys.executable,'tests/nr_stage_timing_140.py'])
 files=['OptiScaler/dlssnr/backend/mochizuki_runtime/'+x for x in ['MochizukiStageTiming.h','MochizukiStageQueries.h','MochizukiNrRuntime.cpp','MochizukiNrControls.h','MochizukiInfoBytes.h']]
 (out/'source-hashes.json').write_text(json.dumps({s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in files},indent=2))
if __name__=='__main__':main()

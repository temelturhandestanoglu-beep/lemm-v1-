#!/usr/bin/env python3
"""Focused production policy/build and actual Vulkan tests; no GPU quality claim."""
import argparse,json,pathlib,subprocess,sys,os,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--glslang',type=pathlib.Path);p.add_argument('--prep-shaders',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
rows=[]
def run(name,cmd):
 env=os.environ.copy();env['VK_ICD_FILENAMES']='/usr/lib/chromium/vk_swiftshader_icd.json';r=subprocess.run(list(map(str,cmd)),cwd=ROOT,env=env,capture_output=True,text=True);(a.out/(name+'.log')).write_text(r.stdout+r.stderr);rows.append(dict(name=name,command=list(map(str,cmd)),status=r.returncode));return r.returncode==0
ok=run('policy-build',['g++','-std=c++20','-O2','-I'+str(ROOT),ROOT/'tests/nr_fast_single_140.cpp','-o',a.out.resolve()/'policy'])
if ok:ok=run('policy',[a.out.resolve()/'policy'])
ok=run('shader-build',[sys.executable,ROOT/'tools/build-nr-fast-single.py',*(['--check','--glslang',a.glslang] if a.glslang else ['--verify'])]) and ok
ok=run('contracts',[sys.executable,ROOT/'tests/nr_fast_single_contract_140.py',a.out.resolve()/'contracts']) and ok
ok=run('gpu-build',['g++','-std=c++20','-O2','-I'+str(ROOT/'external/vulkan/include'),ROOT/'tests/nr_fast_single_vulkan_140.cpp','-l:libvulkan.so.1','-o',a.out.resolve()/'vulkan']) and ok
expected={'st_apply_direct.spv':'c578084b64afe49dde65083217deefdf695fab860d6987fcf6b09e4bcadbb3f6','st_apply_direct16.spv':'1bc05f198c2ea9e754cbafd567298da48419d50e1af1106c90d71e409d50f7e0','st_box.spv':'63f642f339a8744284da15da600be83fad64d5b9e9bc34620872a9387bd4dcf9','st_prep_direct.spv':'acb255a39875036b89c872572b2bf42c8c33c1ea929bd774f3eaa5a69c198778','st_prep_direct16.spv':'6d8b338da61ab864e9a97abdb8136d6f107d501e0ad7da0e918e78904df0f33c'}
for name,digest in expected.items():assert hashlib.sha256((a.prep_shaders/name).read_bytes()).hexdigest()==digest,'actual original prep changed'
if ok:ok=run('gpu',[a.out.resolve()/'vulkan',a.prep_shaders.resolve(),ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/fast-single-shaders'])
(a.out/'results.json').write_text(json.dumps(rows,indent=2));sys.exit(0 if ok else 1)

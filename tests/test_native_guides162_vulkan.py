#!/usr/bin/env python3
"""Build and dispatch exact production shaders on software Vulkan; no Windows/SDK execution."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
def expected_scale_rejection(returncode, output):
    return (returncode == 3 and 'native mismatch i=0 actual=8 expected=4 ' in output and
            'F5 changed native vector or direction' in output)

root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--dxc',default='dxc');p.add_argument('--negative-scale',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
f5=(root/'OptiScaler/dlssnr/amd/F5GuideCopy.h').read_text().split('R"(',1)[1].split(')";',1)[0]
full=re.search(r'const char\* cs = R"shader\((.*?)\)shader"',(root/'OptiScaler/dlssnr/amd/LegacyFsrStage.cpp').read_text(),re.S).group(1)
if a.negative_scale:
    original = 'targetMotion[p.xy]=(validMotion||repaired)?v:'
    if original not in f5: raise SystemExit('negative scale mutation anchor missing')
    f5=f5.replace(original,'targetMotion[p.xy]=(validMotion||repaired)?v*2:')
steps=[]
def run(name,command):
    r=subprocess.run(list(map(str,command)),capture_output=True,text=True);(a.out/(name+'.log')).write_text(r.stdout+r.stderr);steps.append(dict(name=name,command=list(map(str,command)),exit=r.returncode));print(name,r.returncode,r.stdout+r.stderr,flush=True);return r.returncode==0
ok=True
dispatch_output=''
for name,shader,ushift,bshift,sshift in [('f5',f5,6,8,9),('full',full,2,4,5)]:
    (a.out/(name+'.hlsl')).write_text(shader)
    ok=run(name+'-compile',[a.dxc,'-spirv','-fspv-use-unknown-image-format','-T','cs_6_0','-E','main','-fvk-u-shift',ushift,0,'-fvk-b-shift',bshift,0,'-fvk-s-shift',sshift,0,a.out/(name+'.hlsl'),'-Fo',a.out/(name+'.spv')]) and ok
ok=run('build',['c++','-std=c++20','-O2','-I'+str(root/'external/vulkan/include'),root/'tests/native_guides162_vulkan.cpp','-l:libvulkan.so.1','-o',a.out/'dispatch']) and ok
if ok:
    dispatched=run('dispatch',[a.out/'dispatch',a.out])
    dispatch_output=(a.out/'dispatch.log').read_text()
    ok=expected_scale_rejection(steps[-1]['exit'],dispatch_output) if a.negative_scale else dispatched
(a.out/'results.json').write_text(json.dumps(dict(passed=ok,shaders={k:hashlib.sha256(v.encode()).hexdigest() for k,v in [('f5',f5),('full',full)]},steps=steps,dispatch_attempted=steps[-1]['name']=='dispatch',software_vulkan=steps[-1]['name']=='dispatch' and (steps[-1]['exit']==0 or expected_scale_rejection(steps[-1]['exit'],dispatch_output)),negative_scale=a.negative_scale,physical_gpu=False,xefg_sdk=False,d3d12=False),indent=2))
raise SystemExit(not ok)

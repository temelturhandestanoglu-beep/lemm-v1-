#!/usr/bin/env python3
"""Source detail shared HLSL/C++ scalar behavior; no GPU/image quality claim."""
import argparse,datetime,hashlib,json,re,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
repo=Path(__file__).resolve().parents[1];out=a.out.resolve()
if out.exists() and any(out.iterdir()):p.error('New or empty evidence directory required')
out.mkdir(parents=True,exist_ok=True);records=[]
for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
    binary=out/('math-'+mode)
    commands=[['c++','-std=c++20','-Wall','-Wextra','-Werror',*flags,'-I'+str(repo/'OptiScaler'),str(repo/'tests/nr_source_detail_math.cpp'),'-o',str(binary)],[str(binary)]]
    for name,command in zip(['compile','run'],commands):
        run=subprocess.run(command,capture_output=True,text=True);(out/(mode+'-'+name+'.log')).write_text(run.stdout+run.stderr)
        records.append({'name':mode+'-'+name,'command':command,'exit_code':run.returncode});print(mode,name,run.returncode,run.stdout.strip(),flush=True)
        if run.returncode:break
shader_path=repo/'OptiScaler/dlssnr/amd/NrSourceDetail.hlsl'
if shader_path.exists():
    shader=shader_path.read_text()
    shader=re.sub(r'cbuffer Parameters\s*:\s*register\(b0\)\s*\{([^}]+)\}',lambda m:m.group(1),shader)
    shader=re.sub(r'\s*:\s*register\([tu]\d+\)','',shader)
    shader=re.sub(r'\[numthreads\([^\]]+\)\]','',shader)
    shader=shader.replace('void main(uint3 id:SV_DispatchThreadID)','void shader_main(uint3 id)').replace('id.xy','int2(id.x,id.y)')
    fixture=(repo/'tests/nr_source_detail_shader.cpp.in').read_text()
    for variant,body in [('production',shader),('mutation-bypass',shader.replace('float stops=NrSourceDetailStops(s,n,strength);','float stops=0.f;')),('mutation-wrong-input',shader.replace('float4 model=modelPicture.Load(int3(p,0));','float4 model=sourcePicture.Load(int3(p,0));'))]:
        unit=out/(variant+'.cpp');unit.write_text(fixture.replace('// @PRODUCTION_HLSL@',body));binary=out/variant
        command=['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(shader_path.parent),str(unit),'-o',str(binary)]
        compile_run=subprocess.run(command,capture_output=True,text=True);(out/(variant+'-compile.log')).write_text(compile_run.stdout+compile_run.stderr)
        records.append({'name':variant+'-compile','command':command,'exit_code':compile_run.returncode})
        if compile_run.returncode:continue
        run=subprocess.run([str(binary)],capture_output=True,text=True);(out/(variant+'-run.log')).write_text(run.stdout+run.stderr)
        expected_failure=variant.startswith('mutation-');passed=(run.returncode!=0) if expected_failure else (run.returncode==0)
        records.append({'name':variant+'-run','command':[str(binary)],'exit_code':0 if passed else 1,'actual_exit_code':run.returncode,'expected_failure':expected_failure})
        print(variant,'PASS' if passed else 'FAIL',(run.stdout+run.stderr).strip(),flush=True)
files=['OptiScaler/dlssnr/amd/NrSourceDetailCore.h','OptiScaler/dlssnr/amd/NrSourceDetail.hlsl','tests/nr_source_detail_math.cpp','tests/nr_source_detail_shader.cpp.in']
report={'commands':records,'source_sha256':{s:hashlib.sha256((repo/s).read_bytes()).hexdigest() for s in files if (repo/s).exists()},'gpu_executed':False,'windows_executed':False,'scope':'Shared production HLSL scalar calculation and translated production main body compiled as C++; GPU textures/dispatch modeled. Mutation tests must detect bypass and wrong-input faults.','completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');sys.exit(int(any(r['exit_code'] for r in records)))

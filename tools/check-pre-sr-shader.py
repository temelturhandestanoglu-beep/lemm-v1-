#!/usr/bin/env python3
"""Compile exact production stable-destination HLSL; no Windows/GPU execution."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--tools-root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];text=(root/'OptiScaler/dlssnr/amd/PreSrGameSubmission.h').read_text()
shader=re.search(r'inline constexpr char StableShader\[\] = R"\((.*?)\)";',text,re.S).group(1)
a.out.mkdir(parents=True,exist_ok=True);source=a.out/'pre-sr-stable.hlsl';source.write_text(shader)
results=[];env=os.environ.copy();cross=a.tools_root/'windows-cross';env['LD_LIBRARY_PATH']=str(cross/'usr/lib/x86_64-linux-gnu')+':'+env.get('LD_LIBRARY_PATH','')
for entry,profile in [('vs','vs_6_0'),('ps','ps_6_0')]:
    command=[str(cross/'dxc/bin/dxc'),'-T',profile,'-E',entry,str(source),'-Fo',str(a.out/(entry+'.dxil'))]
    r=subprocess.run(command,env=env,capture_output=True,text=True);results.append({'entry':entry,'profile':profile,'command':command,'exit':r.returncode,'output':r.stdout+r.stderr})
report={'source_sha256':hashlib.sha256(shader.encode()).hexdigest(),'production_compiler':'D3DCompile','production_profiles':['vs_5_0','ps_5_0'],'production_flags':[0,0],'validation_compiler':'DXC','gpu_executed':False,'results':results,'passed':all(x['exit']==0 for x in results)}
(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));raise SystemExit(0 if report['passed'] else 1)

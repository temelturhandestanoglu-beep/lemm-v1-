#!/usr/bin/env python3
"""Recompile shipped AE shaders; verify source, embedded source and bytecode identity."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--dxc',type=Path,default=os.environ.get('LEMMYLEVNI_DXC'));a=p.parse_args()
if not a.dxc: p.error('--dxc or LEMMYLEVNI_DXC is required')
a.dxc=a.dxc.resolve();a.out.mkdir(parents=True,exist_ok=True)
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
rows=[]
for name,common in [('AE','AE_Common.h'),('AE_Fallback','AE_Fallback_Common.h')]:
 directory=root/'OptiScaler/shaders/auto_exposure';source=directory/'precompile'/(name+'.hlsl');cso=directory/'precompile'/(name+'_Shader.cso');header=directory/'precompile'/(name+'_Shader.h');mirror=directory/common
 embedded=mirror.read_text().split('R"(',1)[1].rsplit(')"',1)[0].strip();source_match=embedded==source.read_text().strip()
 compiled=a.out/(name+'.cso');command=[str(a.dxc),'-T','cs_6_0','-E','CSMain','-O3','-Qstrip_debug','-Qstrip_reflect',str(source),'-Fo',str(compiled)]
 result=subprocess.run(command,text=True,capture_output=True);(a.out/(name+'.compile.log')).write_text(result.stdout+result.stderr)
 header_bytes=bytes(int(x,16) for x in re.findall(r'0x([0-9a-fA-F]{2})',header.read_text()))
 match=result.returncode==0 and compiled.read_bytes()==cso.read_bytes()==header_bytes
 row=dict(shader=name,passed=source_match and match,command=command,exit_code=result.returncode,source_mirror_equal=source_match,compiled_header_cso_equal=match,profile='cs_6_0',entrypoint='CSMain',source_sha256=sha(source),mirror_sha256=sha(mirror),cso_sha256=sha(cso),header_sha256=sha(header));rows.append(row);print(name,row['passed'],flush=True)
receipt=dict(passed=all(x['passed'] for x in rows),compiler=str(a.dxc),compiler_sha256=sha(a.dxc),scope='DXIL compilation and byte identity; no Windows or physical GPU execution',shaders=rows)
(a.out/'results.json').write_text(json.dumps(receipt,indent=2)+'\n');raise SystemExit(not receipt['passed'])

#!/usr/bin/env python3
"""Compile the exact native preview vertex/pixel strings with Microsoft SM5."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
for name in ['toolchain','d3dcompiler','runner','out']:p.add_argument('--'+name,type=Path,required=True)
a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
header=(root/'OptiScaler/legacy_motion/native/diagnostics/NativeDebugRenderer103.h').read_text()
host=(root/'tools/f5-sm5-compile.c').read_text();steps=[]
def run(command,cwd):
 command=list(map(str,command));r=subprocess.run(command,cwd=cwd,text=True,capture_output=True,timeout=120)
 steps.append(dict(command=command,exit=r.returncode,output=r.stdout+r.stderr));print(r.stdout+r.stderr,end='')
 (out/'steps.json').write_text(json.dumps(steps,indent=2)+'\n');r.check_returncode()
for name,profile in [('PreviewVertex103','vs_5_0'),('PreviewPixel103','ps_5_0')]:
 shader=re.search(r'inline constexpr char '+name+r'\[\]=R"\((.*?)\)";',header,re.S)
 if not shader:raise ValueError('exact production shader missing: '+name)
 directory=out/name;directory.mkdir();(directory/'tools').mkdir()
 # The tiny compiler host is identical except for the stage passed to D3DCompile.
 (directory/'tools/f5-sm5-compile.c').write_text(host.replace('cs_5_0',profile))
 run(['python3',root/'tools/build-f5-sm5-compiler.py','--repo',directory,'--toolchain',a.toolchain.resolve(),
      '--d3dcompiler',a.d3dcompiler.resolve(),'--out',directory/'compiler'],root)
 (directory/'shader.hlsl').write_text(shader.group(1))
 run([a.runner.resolve(),directory/'compiler/compile.exe','shader.hlsl','shader.cso','main','native diagnostic'],directory)
 if not (directory/'shader.cso').read_bytes().startswith(b'DXBC'):raise ValueError('Microsoft DXBC absent')
(out/'results.json').write_text(json.dumps(dict(passed=True,stages=2,microsoft_sm5=True,
 header_sha256=hashlib.sha256(header.encode()).hexdigest(),steps=steps),indent=2)+'\n')

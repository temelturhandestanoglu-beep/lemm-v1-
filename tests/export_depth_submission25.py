#!/usr/bin/env python3
"""Export exact production headers and native WARP runner. Refuse unexpected files or reused outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--with-hooks',action='store_true',help='Include source-extracted native callback acceptance')
    a=p.parse_args(); r=a.repo.resolve(); out=a.out.resolve()
    if out.exists() and any(out.iterdir()): p.error('Choose an empty output directory')
    paths=[f'OptiScaler/dlssnr/amd/{name}.h' for name in ('DepthSubmission','DepthGuideLease','DepthProvenance','Dx12SceneDepth')]
    paths+=['OptiScaler/dlssnr/submission/SubmissionTls.h','tests/depth_submission25/depth_warp.cpp',
            'OptiScaler/include/detours/detours.h','OptiScaler/library/detours/detours.lib',
            'tests/depth_submission25/ownership_helpers.h','tests/depth_submission25/verify_native.py',
            'tests/depth_submission25/run.ps1','tests/export_depth_submission25.py']
    if a.with_hooks:
        paths+=['OptiScaler/hooks/D3D12_Hooks.cpp','OptiScaler/dlssnr/amd/AmdBridge.cpp',
                'tests/depth_submission25/native_hooks.cpp.in','tests/depth_submission25/prepare_native_hooks.py',
                'tests/depth_submission25/run_hooks.ps1','tests/depth_submission25/verify_hooks.py']
    revision=subprocess.check_output(['git','-C',str(r),'rev-parse','HEAD'],text=True).strip()
    rows=[]; copies=[]
    for path in paths:
        target=path if path.startswith('OptiScaler/') else Path(path).name
        named=f'{revision}:{path}'
        result=subprocess.run(['git','-C',str(r),'show',named],capture_output=True)
        if result.returncode: p.error(f'Input is not committed at HEAD: {path}')
        data=result.stdout
        if not (r/path).is_file() or (r/path).read_bytes()!=data:
            p.error(f'Input differs from HEAD: {path}')
        blob=subprocess.check_output(['git','-C',str(r),'rev-parse',named],text=True).strip()
        rows.append(dict(path=str(target),source=path,size=len(data),
                         sha256=hashlib.sha256(data).hexdigest(),git_blob=blob))
        copies.append((target,data))
    out.mkdir(parents=True,exist_ok=True)
    for target,data in copies:
        (out/target).parent.mkdir(exist_ok=True,parents=True);(out/target).write_bytes(data)
    (out/'manifest.json').write_text(json.dumps(dict(schema=2,revision=revision,
        source_matches_revision=True,inputs=rows),indent=2)+'\n')
    if a.with_hooks:
        subprocess.run([sys.executable,str(r/'tests/depth_submission25/prepare_native_hooks.py'),
                        '--repo',str(r),'--out',str(out)],check=True)
        generated=json.loads((out/'native-hooks-input-manifest.json').read_text())
        if not generated['source_matches_revision'] or generated['revision']!=revision:
            p.error('Generated hook callbacks differ from the frozen source')
if __name__=='__main__':main()

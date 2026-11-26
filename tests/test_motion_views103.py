#!/usr/bin/env python3
"""Compile the shipped shader with Microsoft SM5, compare DXBC, and read every view back on CPU Vulkan."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
for name in ('compiler','runner','dxc','icd','out'):
    p.add_argument('--'+name,type=Path,required=True)
p.add_argument('--write-bytecode',action='store_true')
args=p.parse_args()
out=args.out.resolve()
out.mkdir(parents=True,exist_ok=False)
directory=root/'OptiScaler/legacy_motion/native/diagnostics'
source=directory/'MotionViews.hlsl'
header=directory/'MotionViewsBytecode.h'
shutil.copyfile(source,out/source.name)
steps=[]
def run(command):
    command=list(map(str,command))
    env=dict(os.environ,VK_ICD_FILENAMES=str(args.icd.resolve()))
    result=subprocess.run(command,cwd=out,env=env,text=True,capture_output=True,timeout=120)
    steps.append(dict(command=command,exit=result.returncode,output=result.stdout+result.stderr))
    print(result.stdout+result.stderr,end='',flush=True)
    (out/'steps.json').write_text(json.dumps(steps,indent=2)+'\n')
    result.check_returncode()

run([args.runner.resolve(),args.compiler.resolve(),source.name,'MotionViews.cso','main',source.name])
code=(out/'MotionViews.cso').read_bytes()
digest=hashlib.sha256(source.read_bytes()).hexdigest()
head='// Microsoft D3DCompile cs_5_0 O3; source SHA-256 '+digest+'\n#pragma once\nnamespace native::motion_debug {\ninline constexpr unsigned char Bytecode[] = {\n'
rows=''.join('    '+', '.join(f'0x{x:02x}' for x in code[i:i+16])+',\n' for i in range(0,len(code),16))
expected=head+rows+'};\n}\n'
if args.write_bytecode:header.write_text(expected)
if not code.startswith(b'DXBC') or expected!=header.read_text():raise ValueError('source / Microsoft DXBC mismatch')
run([args.dxc.resolve(),'-T','cs_6_0','-E','main','-spirv','-fspv-use-unknown-image-format','-fvk-u-shift','8','0','-fvk-b-shift','10','0',source.name,'-Fo','views.spv'])
run(['c++','-std=c++20','-O2','-I'+str(root/'external/vulkan/include'),root/'tests/motion_views103_vulkan.cpp','-l:libvulkan.so.1','-o','dispatch'])
run([out/'dispatch',out/'views.spv'])
run(['c++','-std=c++20','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',root/'tests/motion_evidence103.cpp','-o','evidence'])
run([out/'evidence'])
(out/'results.json').write_text(json.dumps(dict(passed=True,software_vulkan=True,physical_gpu=False,native_windows=False,
    source_sha256=digest,dxbc_sha256=hashlib.sha256(code).hexdigest(),steps=steps),indent=2)+'\n')

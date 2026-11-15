#!/usr/bin/env python3
"""Run the production depth owner with mocked COM, D3D calls and monotonic time."""
from pathlib import Path
import argparse, os, subprocess, tempfile
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--source-root',type=Path,default=ROOT);p.add_argument('--case',default='all');a=p.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)
    header=(a.source_root/'OptiScaler/with_dx12/dx11_depth_crossing.h').read_text()
    # Keep the complete class; only system includes are supplied by boundary fakes.
    header='\n'.join(line for line in header.splitlines() if not line.startswith(('#include','#pragma once')))
    fence=(a.source_root/'OptiScaler/misc/GpuFence.h').read_text()
    batch=(a.source_root/'OptiScaler/misc/GpuRetirement.h').read_text()
    shared='\n'.join(line for line in (fence+'\n'+batch).splitlines() if not line.startswith(('#include','#pragma once')))
    fixture=(ROOT/'tests/depth_crossing_recovery.cpp.in').read_text().replace('// @GPU@',shared).replace('// @OWNER@',header)
    cpp=out/'test.cpp';cpp.write_text(fixture)
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-no-pie',str(cpp),'-o',str(out/'test')],check=True)
    subprocess.run([str(out/'test'),a.case],check=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})

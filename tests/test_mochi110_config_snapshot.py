#!/usr/bin/env python3
"""Actual core INI readers against an accepted native epoch and concurrent disk edits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];core=root/'third_party/mochizuki/windows/src/core'
out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);rows=[]
for embedded,cases in [(0,['file','snapshot','unavailable','chunks']),
                       (1,['file','snapshot','unavailable','chunks','lifetime','concurrent'])]:
    exe=out/f'config-{embedded}'
    command=[os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-pthread',f'-DNR_EMBEDDED_OWNER={embedded}',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie',
             '-I'+str(core),str(root/'tests/mochi110_config_snapshot.cpp'),'-o',str(exe)]
    built=subprocess.run(command,capture_output=True,text=True);(out/f'compile-{embedded}.log').write_text(built.stdout+built.stderr)
    rows.append(dict(case=f'compile-{embedded}',exit_code=built.returncode,command=command))
    if built.returncode:print(built.stderr);continue
    for case in cases:
        run=subprocess.run([str(exe),case,str(out/f'files-{embedded}-{case}')],capture_output=True,text=True,timeout=20,
                           env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
        log=run.stdout+run.stderr;(out/f'{embedded}-{case}.log').write_text(log)
        rows.append(dict(case=f'{embedded}-{case}',exit_code=run.returncode,output=log))
        print(('PASS' if not run.returncode else 'FAIL'),embedded,case,log.strip(),flush=True)
inputs=[core/'nr_ini_network.hpp',core/'nr_ini_int4.hpp',core/'nr_config_input.hpp',root/'tests/mochi110_config_snapshot.cpp',Path(__file__)]
receipt=dict(scope=__doc__,cases=rows,source_sha256={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs if f.exists()},
             physical_gpu=False,windows_executed=False,asan_ubsan=True,leak_sanitizer=False)
(out/'results.json').write_text(json.dumps(receipt,indent=2)+'\n')
raise SystemExit(any(row['exit_code'] for row in rows))

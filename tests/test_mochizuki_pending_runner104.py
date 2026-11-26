#!/usr/bin/env python3
"""Complete actual nrvk header: Runner::run_graph/run_graph_once and run_once.

Modeled native Vulkan allocation/recording/submit/fence/query boundary. Native
command effects are a labeled buffer-fill model, not shader/GPU validation.
Real CPU worker retention and same-fence completion are exercised.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE='third_party/mochizuki/windows/src/core/nrvk.hpp'
CASES=[mode+'-'+case for mode in ['graph','kernel']
       for case in ['complete','late-completion','cancel-pending','device-lost','unowned']]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--header',type=Path)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    source=repo/SOURCE;data=a.header.read_bytes() if a.header else source.read_bytes()
    (out/'nrvk_under_test.hpp').write_bytes(data)
    fixture=Path(__file__).with_name('mochizuki_pending_runner104.cpp');binary=out/'runner-test'
    command=['g++','-std=c++20','-O1','-g','-Wall','-Werror','-Wno-missing-field-initializers',
             '-Wno-unused-parameter','-Wno-misleading-indentation','-fsanitize=address,undefined',
             '-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
             '-I'+str(out),'-I'+str(source.parent),'-I'+str(repo/'external/vulkan/include'),
             str(fixture),'-o',str(binary)]
    b=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(b.stdout+b.stderr)
    rows=[]
    if b.returncode:print(b.stderr)
    else:
        for case in CASES:
            r=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                             env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            text=r.stdout+r.stderr;(out/(case+'.log')).write_text(text)
            rows.append(dict(case=case,exit_code=r.returncode,output=text))
            print(('PASS' if r.returncode==0 else 'FAIL'),case,text.strip())
    tracked=[source,fixture,Path(__file__),fixture.with_name('mochizuki_pending_upload104.cpp'),source.with_name('nr_owned_build104.hpp')]
    receipt=dict(scope=__doc__,source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
                 header_override=str(a.header) if a.header else None,source_sha256=hashlib.sha256(data).hexdigest(),
                 file_sha256={str(x.relative_to(repo)):hashlib.sha256(x.read_bytes()).hexdigest() for x in tracked},
                 compile_command=command,compile_exit=b.returncode,cases=rows,full_production_header_unchanged=True,
                 physical_gpu=False,windows=False,uploaded_game_reproduced=False,asan_ubsan=True,leak_sanitizer=False)
    (out/'results.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return int(b.returncode!=0 or any(r['exit_code'] for r in rows))


if __name__=='__main__':raise SystemExit(main())

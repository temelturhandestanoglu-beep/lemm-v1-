#!/usr/bin/env python3
"""Actual Present source selection + NR lifecycle; modeled D3D12/provider boundaries only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from test_lmxxf_own_submit import function

ROOT = Path(__file__).resolve().parents[1]
CASES = ('single-source', 'alternating-mochi', 'daniel-owner', 'failed-daniel', 'async-rebind',
         'pending-retirement', 'bridge-owner', 'generation', 'capacity', 'two-devices', 'request-change')

def render(body):
    methods = '\n'.join(function(body, name) for name in
        ('bool UpdateNr(', 'bool RetireNrSource(', 'void PollNrRetirement('))
    for name in ('bool RetireSourceBinding(', 'void PollSourceRetirement('):
        if name in body:
            methods += '\n' + function(body, name)
    registry = ''
    if 'inline bool ClaimDanielSource(Context* owner)' in body:
        registry = '\n'.join(function(body, name+'\n{') for name in
            ('inline bool ClaimDanielSource(Context* owner)', 'inline void ReleaseDanielSource(Context* owner)'))
    else:
        registry = 'inline bool ClaimDanielSource(Context*){return true;} inline void ReleaseDanielSource(Context*){}'
    selector = function(body, 'inline bool Follow(')
    if 'inline bool FollowSource(' in body:
        selector += '\n' + function(body, 'inline bool FollowSource(')
    else:
        selector += '\ninline bool FollowSource(ID3D12Device* d,ID3D12CommandQueue* q,DlssNr::LegacyFrame::SourceStamp){return Follow(d,q);}'
        methods += '\nbool RetireSourceBinding(DlssNr::LegacyFrame::SourceStamp source){return RetireNrSource(source);} void PollSourceRetirement(){PollNrRetirement();}'
    calls = {}
    for route, name in (('SWAP', 'inline bool Render('), ('RESOURCE', 'inline bool RenderResource(')):
        section = body[body.index(name):]
        calls[route] = re.search(r'!\s*(Follow(?:Source)?\([^\n;]+\))\s*\)', section).group(1)
    fixture = (ROOT/'tests/nr_source_ownership103.cpp.in').read_text()
    for key, value in dict(METHODS=methods, REGISTRY=registry, SELECTOR=selector,
                           SWAP=calls['SWAP'], RESOURCE=calls['RESOURCE']).items():
        fixture = fixture.replace('// @'+key+'@', value)
    return fixture, calls

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(); out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    path = ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h'; body = path.read_text()
    rendered, calls = render(body)
    source = out/'source-owner.cpp'; source.write_text(rendered); binary = out/'source-owner'
    command = ['c++','-std=c++20','-O1','-g','-pthread','-Wall','-Wextra','-Werror',
               '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie',
               '-I'+str(ROOT/'OptiScaler'),str(source),'-o',str(binary)]
    built = subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr); records = []
    if built.returncode:
        print(built.stderr)
    else:
        for case in CASES:
            run = subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                                 env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            record = dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr)
            records.append(record); (out/(case+'.log')).write_text(record['output'])
            print(case, run.returncode, record['output'].strip())
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=built.returncode,compile_command=command,
        cases=records,actual_render_calls=calls,production_sha256=hashlib.sha256(body.encode()).hexdigest(),
        windows_executed=False,gpu_executed=False,real_host_executed=False),indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in records))

if __name__ == '__main__':
    raise SystemExit(main())

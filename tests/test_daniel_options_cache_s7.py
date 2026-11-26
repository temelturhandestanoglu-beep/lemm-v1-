#!/usr/bin/env python3
"""Execute the real DLSSG_Common declaration and options/lifecycle bodies.
External SDK, config, health and device boundaries are test doubles. No GPU.
The regression target is redundant calls AND unsafe reuse after failure/reset.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def body(text, signature):
    start = text.index(signature)
    brace = text.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    sanitizer_options = os.environ.get('ASAN_OPTIONS', 'detect_leaks=1')
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    root = repo/'OptiScaler/framegen/dlssg'
    header = re.sub(r'^\s*#(?:include|pragma once).*$', '', (root/'DLSSG_Common.h').read_text(), flags=re.M)
    implementation = (root/'DLSSG_Common.cpp').read_text()
    implementation = implementation[implementation.index('feature_version DLSSG_Common::Version()'):
                                    implementation.index('void DLSSG_Common::ClearTemporalCamera()')]
    implementation += '\n' + body((root/'DLSSG_Common.cpp').read_text(), 'void DLSSG_Common::ClearTemporalCamera()')
    fixture = (Path(__file__).with_suffix('.cpp.in')).read_text()
    source = fixture.replace('// @HEADER@', header).replace('// @IMPLEMENTATION@', implementation)
    generated = out/'options.cpp'; generated.write_text(source)
    binary = out/'options-test'
    command = ['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
               '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer',
               '-fno-pie','-no-pie','-pthread','-I'+str(repo/'OptiScaler'),
               '-I'+str(repo/'external/streamline'),str(generated),'-o',str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    cases = ['repeat','query-in-flight','count-change','dynamic-change','viewport-change','setter-change','failed-set',
             'failed-after-success','failed-reflex','failed-reflex-cache-hit','missing-set','missing-reflex',
             'off-not-cached','query-reset','query-failure-reset','inactive-deactivate','second-owner',
             'pending-disable-hit','health-failure-hit','markers-change','non-daniel','output-switch',
             'external-change-hit','external-change-in-set','reset-in-flight','equivalent-padding',
             'next-extension','old-version','new-version','wrong-type','nan','inf','new-object','zero-target-change',
             'hook-reentry','viewport-change-in-set','viewport-change-hit','estimate-side-effect','future-flag']
    fields = ['mode','numFramesToGenerate','flags','dynamicResWidth','dynamicResHeight','numBackBuffers',
              'mvecDepthWidth','mvecDepthHeight','colorWidth','colorHeight','colorBufferFormat','mvecBufferFormat',
              'depthBufferFormat','hudLessBufferFormat','uiBufferFormat','onErrorCallback','bReserved15',
              'queueParallelismMode','enableUserInterfaceRecomposition','dynamicTargetFrameRate']
    cases += ['field-'+f for f in fields]
    # These exercise the same production bodies with the packaged ANR identity.
    # Do not broaden the old non-Daniel test: unknown custom providers stay uncached.
    anr_cases = [case for case in cases if case not in ('non-daniel', 'health-failure-hit')]
    cases += ['provider-switch', 'anr-provider-hit-callback', 'anr-custom-name-hit-callback',
              'anr-provider-set-callback', 'anr-custom-name-set-callback', 'anr-case-insensitive-name',
              'anr-unknown-names', 'anr-failed-count-keeps-accepted']
    cases += ['anr-'+case for case in anr_cases]
    records=[]
    if build.returncode:
        print(build.stderr)
    else:
        for case in cases:
            try:
                r=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20,
                                 env={**os.environ,'ASAN_OPTIONS':sanitizer_options})
                row={'case':case,'exit_code':r.returncode,'output':r.stdout+r.stderr}
            except subprocess.TimeoutExpired:
                row={'case':case,'exit_code':124,'output':'Test timed out (not a pass).'}
            records.append(row);(out/(case+'.log')).write_text(row['output'])
            print(('PASS ' if row['exit_code']==0 else 'FAIL ')+case+' '+row['output'].strip())
    paths=[root/'DLSSG_Common.h',root/'DLSSG_Common.cpp',root/'DLSSGStateQuery103.h']
    if (root/'DanielOptionsCache.h').exists():paths.append(root/'DanielOptionsCache.h')
    if (root/'OptionsProvider.h').exists():paths.append(root/'OptionsProvider.h')
    report={'compile_exit_code':build.returncode,'command':command,'cases':records,
            'asan_options':sanitizer_options,
            'passed':sum(r['exit_code']==0 for r in records),'total':len(cases),
            'production_sha256':{str(p.relative_to(repo)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            'scope':'Actual Common class/options bodies and real SDK option structures; SDK/OS/config/health doubles',
            'windows_executed':False,'gpu_executed':False,'real_sdk_executed':False}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(build.returncode!=0 or len(records)!=len(cases) or any(r['exit_code'] for r in records))

if __name__=='__main__':raise SystemExit(main())

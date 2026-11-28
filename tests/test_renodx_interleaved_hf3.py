#!/usr/bin/env python3
"""Real Windows RenoDX Stage preparation/recording, modeled Vulkan boundaries.

The full production implementation runs unchanged. Shader bytes and external
GPU API/handles are modeled, and the neural-network callback counts scheduling.
This proves CPU-side preparation, admission and ownership, not GPU pixels,
driver compilation time, model execution or physical game acceptance.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--case',action='append')
    args=parser.parse_args();repo=args.repo.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    core=repo/'third_party/mochizuki/windows/src/core'
    source=core/'nr_renodx.cpp';snapshot=out/'renodx_under_test.cpp';snapshot.write_bytes(source.read_bytes())
    shaders=out/'shaders';shaders.mkdir(exist_ok=True)
    names=sorted(set(re.findall(r'\bload\(\s*(?:m\.)?programs\[[^\]]+\],\s*"([^"]+)"',source.read_text())))
    for name in names:(shaders/('renodx_'+name+'.spv')).write_bytes(struct.pack('<5I',0x07230203,0x10000,0,1,0))
    shader_dir=repo/'third_party/mochizuki/windows/shaders/renodx-fast'
    shader_sources=[shader_dir/name for name in ('il.comp','il0.comp')]
    for shader in shader_sources:
        glsl=shader.read_text()
        # These are the producer/reader branches modeled by the push-constant trace.
        for signature in ('if ((pc.flags & 652u) != 0u) imageStore(Trust', 'const float w = live ? imageLoad(Trust',
                          'if (STEP == 0u && (pc.flags & 536870912u) != 0u)', 'if (STEP == 4u)',
                          'const float trust = imageLoad(Trust', 'else if ((pc.flags & 262144u) != 0u)'):
            assert signature in glsl,(shader,signature)
    cases=args.case or [f'trust-{kind}-{p}-3' for p in (1,2) for kind in ('both','fill-only','debug-only','disabled')]+[f'prepared-{p}-{n}' for p in (1,2) for n in range(2,9)]+[
        'grade-1-3','grade-2-3','ring-gap-1-3','ring-gap-2-3','gap-1-3','gap-2-3','cold-gap-1-3','cold-gap-2-3',
        'mismatch-off-on','capacity-1-3','capacity-2-3','mismatch-count','mismatch-preset','after-record','depth-borrow-cleanup',
        'legacy-1-3','legacy-2-3','fault-gpu-1-3','fault-gpu-2-3','fault-cpu-1-3','fault-cpu-2-3',
        'preset-default','preset-env-1','preset-env-2','preset-invalid-env']
    exe=out/'renodx-hf3-test'
    command=[os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-pthread','-DNR_EMBEDDED_OWNER=1',
        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer',
        '-fno-pie','-no-pie','-ffunction-sections','-fdata-sections','-Wl,--gc-sections',
        '-I'+str(out),'-I'+str(core),'-I'+str(repo/'tests'),'-I'+str(repo/'external/vulkan/include'),
        str(repo/'tests/renodx_interleaved_hf3.cpp'),str(snapshot),'-o',str(exe)]
    built=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    results=[]
    if built.returncode:print('COMPILE FAIL',built.stderr[-6000:])
    else:
        for case in cases:
            env={k:v for k,v in os.environ.items() if not k.startswith('NR_')}
            env.update(ASAN_OPTIONS='detect_leaks=0',LSAN_OPTIONS='detect_leaks=0')
            if case.startswith('trust-'):
                env.update(NR_IL_FILL='0' if 'debug-only' in case or 'disabled' in case else '1',
                           NR_IL_DEBUG='0' if 'fill-only' in case or 'disabled' in case else '1',
                           NR_IL_TRUST='0',NR_IL_VTRUST='0',NR_IL_BOX='0')
            if case.startswith('ring-gap'):env['NR_IL_HIST']='0'
            if case in ('preset-env-1','preset-env-2'):env['NR_IL_PRESET']=case[-1]+'-legacy-first-character'
            elif case=='preset-invalid-env':env['NR_IL_PRESET']='9'
            run=subprocess.run([str(exe),case,str(shaders)],capture_output=True,text=True,timeout=60,env=env)
            text=run.stdout+run.stderr;(out/(case+'.log')).write_text(text)
            results.append(dict(case=case,exit_code=run.returncode,output=text))
            print(text.strip() if run.returncode else text.strip().splitlines()[-1])
    tracked=[source,core/'nr_renodx.hpp',core/'nr_gpu_completion.hpp',repo/'tests/mochi110_allocation_ledger.hpp',
        repo/'tests/renodx_interleaved_hf3.cpp',Path(__file__),*shader_sources]
    report=dict(scope=__doc__,inputs={str(f.relative_to(repo)):hashlib.sha256(f.read_bytes()).hexdigest() for f in tracked},
        command=command,compile_exit=built.returncode,cases=results,total=len(cases),
        passed=sum(r['exit_code']==0 for r in results),physical_gpu=False,windows=False,asan_ubsan=True,
        leak_sanitizer=False,shader_fixtures=names)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f"{report['passed']}/{report['total']} cases passed")
    return int(built.returncode!=0 or report['passed']!=report['total'])


if __name__=='__main__':raise SystemExit(main())

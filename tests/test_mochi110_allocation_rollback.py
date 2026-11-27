#!/usr/bin/env python3
"""Actual nrvk image/one_shot and complete RenoDX Stage constructor rollback.

Only Vulkan API results/handles and minimal shader-file bytes are modeled. Uses
full unchanged production sources, real file/reflection/container code, ASan and
UBSan. Does not execute a GPU, shader, Windows driver or neural network.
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
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    core=repo/'third_party/mochizuki/windows/src/core'
    header=(core/'nrvk.hpp').read_bytes();source=(core/'nr_renodx.cpp').read_bytes()
    (out/'nrvk_under_test.hpp').write_bytes(header);(out/'renodx_under_test.cpp').write_bytes(source)
    shaders=out/'shaders';shaders.mkdir(exist_ok=True)
    # Shader execution is an explicit boundary; the real loader and reflection
    # consume minimal valid headers, and Vulkan creation checks their bytes.
    names=sorted(set(re.findall(r'm\.load\(m\.programs\[.*?\], "([^"]+)"',source.decode())))
    for name in names:(shaders/('renodx_'+name+'.spv')).write_bytes(struct.pack('<5I',0x07230203,0x10000,0,1,0))
    cases={
        'image':['image-faults','shared-heap-faults','shared-overflow-faults','transition-faults','no-memory-type',
                 'deferred-bad-alloc','owned-timeout','owned-device-lost','native-timeout','native-device-lost'],
        'renodx':['sdr-success','hdr-success','sdr-gpu-faults','hdr-gpu-faults','sdr-cpu-faults','hdr-cpu-faults']}
    results=[];commands={};compiles={}
    for kind,fixture in [('image','mochi110_image_cleanup.cpp'),('renodx','mochi110_renodx_ctor.cpp')]:
        exe=out/(kind+'-test')
        command=[os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-pthread','-DNR_EMBEDDED_OWNER=1',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer',
                 '-fno-pie','-no-pie','-ffunction-sections','-fdata-sections','-Wl,--gc-sections',
                 '-I'+str(out),'-I'+str(core),'-I'+str(repo/'tests'),'-I'+str(repo/'external/vulkan/include'),
                 str(repo/'tests'/fixture)]
        if kind=='renodx':command.append(str(out/'renodx_under_test.cpp'))
        command+=['-l:libvulkan.so.1','-o',str(exe)];commands[kind]=command
        built=subprocess.run(command,capture_output=True,text=True);compiles[kind]=built.returncode
        (out/(kind+'-compile.log')).write_text(built.stdout+built.stderr)
        if built.returncode:print(kind,'COMPILE FAIL',built.stderr[-6000:]);continue
        for case in cases[kind]:
            run=subprocess.run([str(exe),case]+([str(shaders)] if kind=='renodx' else []),capture_output=True,text=True,timeout=30,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            value=run.stdout+run.stderr;(out/(case+'.log')).write_text(value)
            results.append(dict(case=case,exit_code=run.returncode,output=value))
            print(('PASS' if run.returncode==0 else 'FAIL'),case,value.strip())
    tracked=[core/'nrvk.hpp',core/'nr_renodx.cpp',core/'nr_owned_build104.hpp',
             repo/'tests/mochi110_image_cleanup.cpp',repo/'tests/mochi110_renodx_ctor.cpp',
             repo/'tests/mochi110_allocation_ledger.hpp',Path(__file__)]
    report=dict(scope=__doc__,inputs={str(f.relative_to(repo)):hashlib.sha256(f.read_bytes()).hexdigest() for f in tracked},
                commands=commands,compiles=compiles,cases=results,passed=sum(r['exit_code']==0 for r in results),
                total=sum(map(len,cases.values())),physical_gpu=False,windows=False,asan_ubsan=True,
                leak_sanitizer=False,leak_check='exact simulated Vulkan ownership and destruction-order ledger',shader_fixtures=names)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f"{report['passed']}/{report['total']} cases passed")
    return int(any(compiles.values()) or report['passed']!=report['total'])
if __name__=='__main__':raise SystemExit(main())

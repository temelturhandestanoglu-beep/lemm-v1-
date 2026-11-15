#!/usr/bin/env python3
"""Execute actual runtime Producer/Follow with real std::vector OOM injection.

No Vulkan/Windows/GPU execution. COM counters expose ownership leaks on fresh
registration and registry growth; normal, repeat, reserved-capacity and failed
cross-queue Wait paths are positive controls. Expected to fail before the fix.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    path=ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
    source=path.read_text()
    producer=source[source.index('IUnknown* Identity(IUnknown* object)'):source.index('// The frames handed to the Vulkan side')]
    start=source.index('    HRESULT Follow(ID3D12CommandQueue* producer)')
    follow=source[start:source.index('    // A frame is on the Vulkan queue',start)]
    fixture=(ROOT/'tests/nr_producer_oom_fixture_157.cpp.in').read_text()
    unit=fixture.replace('// @PRODUCER@',producer).replace('// @FOLLOW@',follow)
    (args.out/'producer-oom.cpp').write_text(unit)
    commands=[]
    def run(name,command):
        result=subprocess.run(list(map(str,command)),capture_output=True,text=True)
        (args.out/(name+'.log')).write_text(result.stdout+result.stderr)
        commands.append(dict(name=name,command=list(map(str,command)),exit_code=result.returncode))
        return result
    compiled=run('compile',['c++','-std=c++20','-O1','-Wall','-Wextra','-fsanitize=undefined',
                            '-fno-sanitize-recover=all',args.out/'producer-oom.cpp','-o',args.out/'producer-oom'])
    executed=None;cases=[];summary={}
    if compiled.returncode==0:
        executed=run('ownership',[args.out/'producer-oom'])
        for line in executed.stdout.splitlines():
            if line.startswith('CASE '):cases.append(json.loads(line[5:]))
            if line.startswith('SUMMARY '):summary=json.loads(line[8:])
    passed=compiled.returncode==0 and executed is not None and executed.returncode==0 and len(cases)==7
    report=dict(passed=passed,source=str(path),
                source_revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
                production_body_sha256=hashlib.sha256((producer+follow).encode()).hexdigest(),
                evidence='Actual production Producer/Follow; COM counters and real std::vector allocator fault injection',
                gpu_executed=False,product_modified=False,commands=commands,cases=cases,summary=summary)
    (args.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    if compiled.returncode:print(compiled.stdout+compiled.stderr)
    if executed:print(executed.stdout+executed.stderr)
    print(json.dumps(dict(passed=passed,results=str(args.out/'results.json'))))
    return 0 if passed else 1

if __name__=='__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""Adversarial sequences against the production Streamline exact-frame table."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    exe = out / 'frame-contract102'
    subprocess.run(['g++', '-std=c++20', '-O2', '-ffast-math', '-Wall', '-Wextra', '-Werror',
                    '-pthread', '-I', str(ROOT/'tests/sl_native103_shims'), '-I', str(ROOT), str(ROOT/'tests/frame_contract102.cpp'), '-o', str(exe)], check=True)
    names = ['interleaved exact tokens', 'unmarked present expires resources', 'foreign marker expires resources',
             'source generation and duplicate present', 'backwards present rejected', 'bounded ring eviction',
             'reopen known exact token without a new serial', 'future UNTIL_PRESENT needs fresh tags',
             'discard revokes snapshots and preserves monotonic watermark']
    records = []
    for case, name in enumerate(names, 1):
        result = subprocess.run([str(exe), str(case)], capture_output=True, text=True, timeout=10)
        records.append(dict(case=case, name=name, passed=result.returncode == 0, exit=result.returncode))
        (out/f'case-{case}.log').write_text(result.stdout+result.stderr)
        print(('PASS' if result.returncode == 0 else 'FAIL') + ' ' + name, flush=True)
    production=(ROOT/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
    body=production[production.index('struct Sl_Inputs::ModernState'):]
    adapter=out/'adapter.cpp'
    adapter.write_text('#include "tests/xefg_streamline_input_140_runtime.h"\n'+body+'\n'+
                       (ROOT/'tests/frame_contract102_adapter.inc').read_text())
    adapter_exe=out/'adapter'
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-pthread','-I',str(ROOT/'tests/sl_native103_shims'),'-I',str(ROOT/'OptiScaler'),'-I',str(ROOT),str(adapter),'-o',str(adapter_exe)],check=True)
    result=subprocess.run([str(adapter_exe)],capture_output=True,text=True,timeout=10)
    records.append(dict(case='adapter',name='actual SL collector interleaving',passed=result.returncode==0,exit=result.returncode))
    (out/'adapter.log').write_text(result.stdout+result.stderr)
    print(('PASS' if result.returncode==0 else 'FAIL')+' actual SL collector interleaving',flush=True)
    clock=(ROOT/'OptiScaler/framegen/IFGFeature.cpp').read_text()
    start=clock.index('UINT64 IFGFeature::StartNewFrame(')
    end=clock.index('\nbool IFGFeature::',start)
    clock_cpp=out/'frame-clock.cpp'
    clock_cpp.write_text((ROOT/'tests/frame_clock102.cpp.in').read_text().replace('BODY',clock[start:end]))
    clock_exe=out/'frame-clock'
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror', '-include', 'chrono', '-include', str(ROOT/'OptiScaler/framegen/FgWarningLimiter.h'), str(clock_cpp),'-o',str(clock_exe)],check=True)
    result=subprocess.run([str(clock_exe)],capture_output=True,text=True,timeout=10)
    records.append(dict(case='clock',name='production exact and legacy frame clocks',passed=result.returncode==0,exit=result.returncode))
    (out/'clock.log').write_text(result.stdout+result.stderr)
    print(('PASS' if result.returncode==0 else 'FAIL')+' production exact and legacy frame clocks',flush=True)
    (out/'results.json').write_text(json.dumps(dict(passed=all(r['passed'] for r in records),
        production_header='OptiScaler/inputs/FG/StreamlineXeFGFrame.h', cases=records,
        hardware_executed=False), indent=2)+'\n')
    return 0 if all(r['passed'] for r in records) else 1

if __name__ == '__main__':
    raise SystemExit(main())

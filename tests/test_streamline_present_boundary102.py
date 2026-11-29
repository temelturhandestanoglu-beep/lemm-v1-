#!/usr/bin/env python3
"""Execute production SL collector plus actual native Present forwarding seams.

The hardware/provider collaborators are controlled CPU fakes. The exact-frame
collector, early probe/passthrough/nonblocking branches, final native forwarding
block and complete nested forwarding helper are copied from production source.
This is not a full FGPresent, Windows, GPU or vendor SDK integration execution.
"""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def function(source, signature):
    start = source.index(signature)
    cursor = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[cursor] == '{') - (source[cursor] == '}')
        cursor += 1
    return source[start:cursor]


def compose():
    collector = (ROOT/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
    collector = collector[collector.index('struct Sl_Inputs::ModernState'):]
    hook = (ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
    start_present = hook.index('HRESULT FGHooks::FGPresent(')
    early = hook[hook.index('    auto* xefgOwner = ',start_present):hook.index('    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;', start_present)]
    start = hook.index('    bool nativeForwarded=false;')
    forward = hook[start:hook.index('\n\n    if (finalImage)', start)]
    nested = function(hook, 'template<class Forward>\nstatic HRESULT ForwardNestedPresent(')
    fixture = (ROOT/'tests/streamline_present_boundary102.cpp.in').read_text()
    return fixture.replace('// @collector@', collector).replace('// @early@', early).replace('// @forward@', forward).replace('// @nested@', nested)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    cpp = out/'boundary.cpp'; cpp.write_text(compose())
    exe = out/'boundary'
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-error=dangling-pointer', '-pthread',
                    '-I', str(ROOT/'tests/sl_native103_shims'), '-I', str(ROOT/'OptiScaler'), '-I', str(ROOT), str(cpp), '-o', str(exe)], check=True)
    cases = ['inactive', 'shutdown', 'nonblocking', 'nested-independent', 'probe', 'foreign',
             'blocked-main', 'blocked-shutdown', 'blocked-nonblocking', 'busy-nonblocking',
             'nested-continuation', 'prepared-main', 'nested-probe', 'nested-foreign',
             'nested-blocked', 'unattributed', 'blocked-generation']
    results = []
    for case in cases:
        for entry in [0, 1]:
            run = subprocess.run([str(exe), case, str(entry)], capture_output=True, text=True, timeout=10)
            name = f'{case}-present{1 if entry else 0}'
            (out/f'{name}.log').write_text(run.stdout+run.stderr)
            results.append(dict(name=name, passed=run.returncode == 0, exit=run.returncode))
            print(('PASS ' if run.returncode == 0 else 'FAIL ')+name, flush=True)
    (out/'results.json').write_text(json.dumps(dict(passed=all(r['passed'] for r in results),
        cases=results, hardware_executed=False, whole_fg_present_executed=False), indent=2)+'\n')
    return 0 if all(r['passed'] for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())

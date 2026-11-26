#!/usr/bin/env python3
"""Run actual provider tag/Present bodies with the actual use ledger and CPU API doubles."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def function(source, signature):
    first = source.index(signature)
    end = source.index('{', first) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[first:end]


p = argparse.ArgumentParser()
p.add_argument('--out', required=True, type=Path)
a = p.parse_args()
root = Path(__file__).resolve().parents[1]
a.out.mkdir(parents=True, exist_ok=True)
source = root / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp'
text = source.read_text()
life = root / 'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h'
life_text = life.read_text()
shim = a.out / 'shims/framegen/lifecycle/FrameLifecycleDx12.h'
shim.parent.mkdir(parents=True, exist_ok=True)
shim.write_text('#pragma once\n#include "tests/frame_lifecycle_dx12_fake.h"\n' +
                life_text[life_text.index('namespace FrameLifecycle::Dx12'):])
helper = root / 'OptiScaler/framegen/xefg/XeFGInputUses103.h'
bodies = function(text, 'bool XeFG_Dx12::TagStoredResource(') + '\n'
bodies += function(text, 'bool XeFG_Dx12::PublishPresentStatus(') + '\n'
if 'void XeFG_Dx12::ObserveInputPresent103(' in text:
    bodies += function(text, 'void XeFG_Dx12::ObserveInputPresent103(') + '\n'
fixture = (root / 'tests/provider_consumers103.cpp.in').read_text()
fixture = fixture.replace('// @helper@', '#include "framegen/xefg/XeFGInputUses103.h"\n#define HAS_INPUT_USES103 1' if helper.exists() else '')
fixture = fixture.replace('// @bodies@', bodies)
cpp = a.out / 'consumers.cpp'
cpp.write_text(fixture)
exe = a.out / 'consumers'
cases = ['only-now', 'until-present', 'wrong-frame', 'wrong-owner', 'failed-present', 'failed-signal',
         'sdk-failure', 'unobserved-list', 'replay', 'application-queue', 'capacity', 'removed-device']
commands = [('compile', ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                         '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread',
                         '-I' + str(a.out / 'shims'), '-I' + str(root), '-I' + str(root / 'OptiScaler'),
                         str(cpp), '-o', str(exe)])]
commands += [(case, [str(exe), case]) for case in cases]
results = []
for name, command in commands:
    run = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=30)
    (a.out / (name + '.log')).write_text(run.stdout + run.stderr)
    print(name, run.returncode, run.stdout + run.stderr, end='\n')
    results.append({'name': name, 'command': command, 'exit_code': run.returncode})
    if name == 'compile' and run.returncode:
        break
paths = [source, life, root / 'OptiScaler/framegen/lifecycle/GpuUseTracker103.inc']
if helper.exists():
    paths.append(helper)
report = {'passed': len(results) == len(commands) and all(item['exit_code'] == 0 for item in results),
          'cases': len(cases),
          'scope': 'Actual XeFG tag/Present/consumer ledger and use tracker; CPU COM/fence/SDK boundaries. No physical GPU evidence.',
          'source_sha256': {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
          'results': results}
(a.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
raise SystemExit(not report['passed'])

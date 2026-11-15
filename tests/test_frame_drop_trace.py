#!/usr/bin/env python3
"""Bounded production recorder and deliberate regression mutations; CPU only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--out', type=Path, required=True)
a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=False)
header = ROOT / 'OptiScaler/telemetry/FrameDropTrace.h'
original = header.read_text()
cases = []
mutations = {
    'production': None,
    'production-fast': None,
    'no-record': ('void Observe(Frame frame)\n    {', 'void Observe(Frame frame)\n    {\n        return;'),
    'wrong-elapsed': ('double(count)*1000./elapsedMs', 'double(count)*1000./1000.'),
    'foreign-epoch': ('return a.owner==b.owner &&', 'return true || a.owner==b.owner &&'),
    'foreign-sdk-context': ('sample.context!=context || ', ''),
    'old-sdk-receipt': ('sample.atMs<minimumObservedAt ||', 'false ||'),
    'entry-as-receipt-clock': ('Rates(frame.atMs,receiptAt);', 'Rates(frame.atMs,frame.atMs);'),
    'retained-as-source-count': ('WeightedRate(At(count-1).sequence-At(first).sequence,span)', 'WeightedRate(intervals,span)'),
    'missing-xefg-batch': ('f.sequence-At(n-1).sequence==1 &&', 'true &&'),
}
for name, mutation in mutations.items():
    directory = a.out / name; directory.mkdir()
    text = original
    if mutation:
        old, new = mutation
        if text.count(old) != 1:
            raise RuntimeError('Mutation anchor missing or ambiguous: ' + name)
        text = text.replace(old, new)
    inc = directory / 'telemetry'; inc.mkdir()
    (inc / header.name).write_text(text)
    (inc / 'GpuTimingPlan.h').write_bytes((header.parent / 'GpuTimingPlan.h').read_bytes())
    binary = directory / 'trace'
    command = ['c++', '-std=c++20', '-O2' if name == 'production-fast' else '-O1',
               '-g', '-pthread', '-ffast-math', '-fsanitize=undefined',
               '-fno-sanitize-recover=all', '-I' + str(directory), '-I' + str(ROOT / 'OptiScaler'),
               str(ROOT / 'tests/frame_drop_trace.cpp'), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (directory / 'compile.log').write_text(build.stdout + build.stderr)
    run = subprocess.run([str(binary)], capture_output=True, text=True) if not build.returncode else None
    output = '' if run is None else run.stdout + run.stderr
    (directory / 'run.log').write_text(output)
    passed = build.returncode == 0 and run is not None and (
        run.returncode == 0 if mutation is None else run.returncode != 0 and 'Assertion' in output)
    cases.append(dict(name=name, passed=passed, command=command, negative=mutation is not None,
                      compile_exit=build.returncode, run_exit=None if run is None else run.returncode,
                      run_sha256=hashlib.sha256(output.encode()).hexdigest()))
    print(name, 'PASS' if passed else 'FAIL')
    if not passed: print(build.stdout + build.stderr + output)
report = dict(passed=all(c['passed'] for c in cases), cases=cases,
              source_sha256=hashlib.sha256(original.encode()).hexdigest(),
              source_unchanged=header.read_text() == original, gpu_executed=False,
              scope='Real fixed-capacity CPU recorder, SDK cache and deliberate mutations. No FPS/GPU measurement.')
(a.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
raise SystemExit(0 if report['passed'] and report['source_unchanged'] else 1)

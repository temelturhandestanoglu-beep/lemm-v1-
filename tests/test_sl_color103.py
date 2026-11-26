#!/usr/bin/env python3
"""Actual modern Streamline Color adapter/retirement bodies; CPU API boundary."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', required=True, type=Path)
args = parser.parse_args()
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
source = (root / 'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
body = source[source.index('struct Sl_Inputs::ModernState'):]
start = source.index('bool native::motion_debug::BeforeNativeResize103(')
brace = source.index('{', start)
depth, end = 1, brace + 1
while depth:
    depth += (source[end] == '{') - (source[end] == '}')
    end += 1
forward = source[start:end].replace('State::Instance().slFGInputs', '(*activeInput103)')
boundary = '''
Sl_Inputs* activeInput103=nullptr;
namespace native::motion_debug {
struct ResizeBoundary103 {bool BeforeResize(IUnknown*){return true;}};
inline ResizeBoundary103& Renderer103(){static ResizeBoundary103 r;return r;}
bool BeforeNativeResize103(IUnknown*);
}
'''
cpp = out / 'sl-color.cpp'
cpp.write_text('#include "tests/xefg_streamline_input_140_runtime.h"\n' + boundary + body + '\n' + forward + '\n' +
               (root / 'tests/sl_color103.cpp.in').read_text())
exe = out / 'sl-color'
command = ['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
           '-I' + str(root / 'tests/sl_native103_shims'), '-I' + str(root), '-I' + str(root / 'OptiScaler'),
           str(cpp), '-o', str(exe)]
build = subprocess.run(command, capture_output=True, text=True)
(out / 'build.log').write_text(build.stdout + build.stderr)
print(build.stdout + build.stderr, end='')
cases = ['native-color-receipt-and-owner', 'transient-color-is-not-an-sdk-copy',
         'evaluate-color-is-not-an-sdk-copy', 'rectangle-only-remains-optional', 'absent-color-remains-optional',
         'last-present-completion-before-resize', 'pending-color-stops-native-resize', 'failed-present-retains-color',
         'failed-signal-retains-color', 'never-consumed-color-retires', 'alias-resize-same-owner',
         'unrelated-resize-does-not-release-color', 'foreign-backbuffer-rejected', 'changed-color-declaration-rejected',
         'same-color-declaration-is-idempotent', 'native-color-full-extent', 'invalid-color-is-rejected',
         'future-color-does-not-cross-present', 'color-release-outside-locks', 'bounded-color-admission',
         'removed-color-slots-do-not-exhaust-capacity','owned-recording-blocks-native-resize',
         'foreign-provider-does-not-block-resize']
records = []
if build.returncode == 0:
    for case in cases:
        result = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=20)
        (out / (case + '.log')).write_text(result.stdout + result.stderr)
        print(result.stdout + result.stderr, end='')
        records.append({'case': case, 'exit': result.returncode, 'passed': result.returncode == 0})
passed = build.returncode == 0 and len(records) == len(cases) and all(r['passed'] for r in records)
(out / 'results.json').write_text(json.dumps({
    'passed': passed, 'cases': records, 'build_exit': build.returncode, 'compile_command': command,
    'physical_gpu': False, 'windows_execution': False,
    'scope': 'Actual modern SL adapter and frame table, with explicit CPU D3D12 queue/fence boundaries.',
    'production_sha256': {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in [
        'OptiScaler/inputs/FG/Streamline_Inputs.cpp', 'OptiScaler/inputs/FG/StreamlineXeFGFrame.h']},
}, indent=2) + '\n')
raise SystemExit(0 if passed else 1)

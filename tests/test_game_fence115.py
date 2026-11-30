#!/usr/bin/env python3
"""E5: execute production Bridge/Exchange and Host around fake OS/D3D boundaries.

The closed wire traces are byte-for-byte compared to the committed 1.1.4 source.
Actual Ensure, DrainControl, Control, Present, Frame, WaitGameFence,
TakeGameFence, Hello, Run, Reply, CompleteFrame and ResumeFrame are not modeled.
No HostProgress/GuideProgress replacement or Call wrapper is introduced.
Compilations and executable cases are deliberately serial.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

BASELINE = 'e5013a88ee12281b31d363ab5cf0125ae170d9ec'
HERE = Path(__file__).resolve().parent
SOURCE_PATHS = (
    'tools/dx9-x86/bridge.h', 'tools/dx9-x86/host.cpp',
    'tools/dx9-x86/dx9_wire.h', 'tools/dx9-x86/dx9_exchange.h',
    'tools/dx9-x86/source_pacing.h', 'OptiScaler/framegen/lifecycle/FrameBundle.h',
)
BRIDGE_CASES = (
    ('enabled-order-text64', 2),
    ('missing-lifecycle-no-offer', 2),
    ('issued-false-reclaim-once', 4),
    ('deferred-answer-drained-once', 5),
    ('refused-drop-reoffer', 6),
    ('refused-rebuild-reoffer', 6),
)
HOST_CASES = (
    ('ready-2ms-copy-after-fence', 7),
    ('timeout-soft50-shared', 8), ('timeout-cap150-shared', 8),
    ('timeout-soft50-memory', 8), ('timeout-cap150-memory', 8),
    ('timeout-soft50-depth', 8), ('timeout-cap150-depth', 8),
    ('timeout-soft50-packed', 8), ('timeout-cap150-packed', 8),
    ('malformed-text13', 9), ('missing-lifecycle', 9), ('missing-game-fence', 9),
    ('completed-value-max', 10),
    ('hello-00', 11), ('hello-01', 11), ('hello-10', 11), ('hello-11', 11),
    ('zero-target', 'additional'), ('reset-failure', 'additional'),
    ('registration-failure', 'additional'), ('wait-failure', 'additional'), ('dead-peer', 'additional'),
    ('take-success', 'additional'), ('take-wrong-generation', 'additional'),
    ('take-unbuilt', 'additional'), ('take-no-event', 'additional'), ('take-open-failure', 'additional'),
    ('release-keeps-event', 'additional'),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def definition(text, marker):
    """Extract the exact balanced C++ definition, ignoring quoted/comment braces."""
    start = text.index(marker)
    opening = text.index('{', start)
    i, depth, state = opening, 0, 'code'
    while i < len(text):
        c = text[i]
        two = text[i:i + 2]
        if state == 'line':
            if c == '\n':
                state = 'code'
        elif state == 'block':
            if two == '*/':
                state = 'code'
                i += 1
        elif state in ('"', "'"):
            if c == '\\':
                i += 1
            elif c == state:
                state = 'code'
        elif two == '//':
            state = 'line'
            i += 1
        elif two == '/*':
            state = 'block'
            i += 1
        elif c in ('"', "'"):
            state = c
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if not depth:
                return text[start:i + 1]
        i += 1
    raise ValueError('unterminated C++ definition: ' + marker)


def read_sources(repo, revision=None):
    if revision:
        return {path: subprocess.check_output(['git', '-C', str(repo), 'show', revision + ':' + path])
                for path in SOURCE_PATHS}
    return {path: (repo / path).read_bytes() for path in SOURCE_PATHS}


def write_log(path, text):
    raw = text.encode()
    if len(raw) > 190000:
        text = raw[:185000].decode(errors='replace') + '\nTRUNCATED sha256=' + digest(raw) + '\n'
    path.write_text(text)


def compile_bridge(source, out):
    out.mkdir(parents=True, exist_ok=True)
    for path in SOURCE_PATHS:
        if path.endswith(('.h',)):
            target = out / 'source' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source[path])
    bridge_text = source['tools/dx9-x86/bridge.h'].decode()
    bridge = definition(bridge_text, 'template <class Api> struct Bridge') + ';'
    substitutions = {
        '    bool Connect(': '    bool Connect(Device*) { return true; }',
        '    static DWORD WINAPI StartHost(': '    static DWORD WINAPI StartHost(void*) { return 1; }',
        '    bool Surface(': '    bool Surface() { return true; }',
        '    void ReportExchange(': '    void ReportExchange(const char*) {}',
    }
    for marker, stub in substitutions.items():
        bridge = bridge.replace(definition(bridge, marker), stub)
    concepts = bridge_text[bridge_text.index('template <class Stage>\nconcept DepthStage'):bridge_text.index('template <class Api> struct Bridge')]
    unit = (HERE / 'game_fence115_bridge.cpp.in').read_text().replace('// @CONCEPTS@', concepts).replace('// @BRIDGE@', bridge)
    cpp = out / 'bridge.cpp'
    cpp.write_text(unit)
    binary = out / 'bridge'
    return compile_unit(cpp, binary, [HERE / 'game_fence115', out / 'source/tools/dx9-x86']), substitutions


def compile_host(source, repo, out):
    out.mkdir(parents=True, exist_ok=True)
    host_text = source['tools/dx9-x86/host.cpp'].decode()
    host = definition(host_text, 'struct Host\n') + ';'
    # These are GPU stage/shader creation boundaries outside E5. Frame's actual
    # DecodeDepth and Release remain real and call counted fake D3D methods.
    substitutions = {
        '    bool DepthShaders(': '    bool DepthShaders() { return true; }',
        '    Result Build(': '    Result Build(const dx9wire::Build& request) { Release(); build = request; built = true; return Result::Ready; }',
        '    Result TakeDepth(': '    Result TakeDepth(const dx9wire::Depth&) { return Result::Ready; }',
    }
    for marker, stub in substitutions.items():
        host = host.replace(definition(host, marker), stub)
    wire = source['tools/dx9-x86/dx9_wire.h'].decode()
    wire_types = wire[wire.index('namespace dx9wire'):wire.index('struct Handle\n')] + '}\n'
    has_fence = '    Result TakeGameFence(' in host_text and 'struct GameFence\n' in wire
    unit = (HERE / 'game_fence115_host.cpp.in').read_text()
    unit = (unit.replace('// @WIRE_TYPES@', wire_types).replace('// @HOST@', host)
            .replace('// @REMAINING@', definition(wire, 'inline DWORD Remaining('))
            .replace('@HAS_GAME_FENCE@', str(int(has_fence))))
    cpp = out / 'host.cpp'
    cpp.write_text(unit)
    binary = out / 'host'
    return compile_unit(cpp, binary, [repo / 'OptiScaler']), substitutions


def compile_unit(cpp, binary, includes):
    command = [os.environ.get('CXX', 'c++'), '-std=c++20', '-fshort-wchar', '-pthread', '-g', '-O1',
               '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
               *['-I' + str(path) for path in includes], str(cpp), '-o', str(binary)]
    result = subprocess.run(command, text=True, capture_output=True, timeout=180)
    write_log(cpp.parent / 'compile.log', result.stdout + result.stderr)
    return {'binary': binary, 'exit_code': result.returncode, 'command': command}


def execute(binary, arguments, log_path):
    command = [str(binary), *arguments]
    try:
        result = subprocess.run(command, text=True, capture_output=True, timeout=20,
                                env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        output, code = result.stdout + result.stderr, result.returncode
    except subprocess.TimeoutExpired as error:
        output, code = str(error), 124
    write_log(log_path, output)
    sanitizer_diagnostics = any(marker in output for marker in (
        'runtime error:', 'ERROR: AddressSanitizer', 'SUMMARY: UndefinedBehaviorSanitizer'))
    process_exit_code = code
    if sanitizer_diagnostics and not code:
        code = 66
    return {'exit_code': code, 'process_exit_code': process_exit_code,
            'sanitizer_diagnostics': sanitizer_diagnostics,
            'output': output.strip()[:4000], 'command': command}


def trace_summary(data):
    at, kinds, typed_frames = 0, [], 0
    while at < len(data):
        magic, version, kind, size = struct.unpack_from('<IIII', data, at)
        if magic != 0x39445850 or version != 2 or at + 16 + size > len(data):
            raise ValueError('malformed trace at byte ' + str(at))
        kinds.append(kind)
        if kind == 9:
            typed_frames += bool(struct.unpack_from('<I', data, at + 16 + 20)[0])
        at += 16 + size
    return {'bytes': len(data), 'sha256': digest(data), 'requests': len(kinds),
            'kind_counts': {str(kind): kinds.count(kind) for kind in sorted(set(kinds))},
            'first_kinds': kinds[:3], 'typed_frames': typed_frames}


def unchanged_methods(source, class_path, markers):
    text = source[class_path].decode()
    return {marker: digest(definition(text, marker).encode()) if marker in text else None for marker in markers}


def source_location(source, path, marker):
    text = source[path].decode()
    if marker not in text:
        return {'path': path, 'line': None, 'marker': marker, 'present': False}
    return {'path': path, 'line': text[:text.index(marker)].count('\n') + 1,
            'marker': marker, 'present': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=HERE.parent)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline-ref', default=BASELINE)
    parser.add_argument('--only', choices=('both', 'bridge', 'host'), default='both')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = read_sources(repo)
    revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    baseline_revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', args.baseline_ref], text=True).strip()
    if baseline_revision != BASELINE:
        raise ValueError('E5 closed equality requires the specified 1.1.4 baseline ' + BASELINE)
    rows, compilations, boundaries, host_layout = [], [], {}, None

    def row(name, item, result):
        rows.append({'case': name, 'e5_6_item': item, **result})
        print(name, 'PASS' if result['exit_code'] == 0 else 'FAIL', flush=True)

    if args.only in ('both', 'bridge'):
        baseline = read_sources(repo, baseline_revision)
        current_build, boundaries['bridge'] = compile_bridge(source, out / 'current-bridge')
        baseline_build, _ = compile_bridge(baseline, out / 'baseline-bridge')
        compilations.extend([current_build, baseline_build])
        if current_build['exit_code'] or baseline_build['exit_code']:
            row('bridge-fixture-compiles', 'prerequisite', {'exit_code': 1, 'output': 'See current-bridge/compile.log and baseline-bridge/compile.log'})
        else:
            for api in ('dxgi', 'd3d9', 'gl'):
                for scenario in ('build', 'depth', '600-frames'):
                    name = 'closed-' + api + '-' + scenario
                    current_trace, baseline_trace = out / (name + '-current.bin'), out / (name + '-baseline.bin')
                    a = execute(current_build['binary'], ['dump', api, scenario, str(current_trace), 'capability'], out / (name + '-current.log'))
                    b = execute(baseline_build['binary'], ['dump', api, scenario, str(baseline_trace), 'capability'], out / (name + '-baseline.log'))
                    same = not a['exit_code'] and not b['exit_code'] and current_trace.read_bytes() == baseline_trace.read_bytes()
                    result = {'exit_code': 0 if same else 1, 'baseline_run': b, 'current_run': a, 'byte_equal': same}
                    if same:
                        result['trace'] = trace_summary(current_trace.read_bytes())
                    row(name, 1 if api == 'dxgi' else 'D.4', result)
            for scenario in ('build', 'depth', '600-frames'):
                name = 'host-capability-absent-' + scenario
                trace = out / (name + '.bin')
                result = execute(current_build['binary'], ['dump', 'dxgi', scenario, str(trace), 'no-capability'], out / (name + '.log'))
                baseline_trace = out / ('closed-dxgi-' + scenario + '-baseline.bin')
                same = not result['exit_code'] and baseline_trace.exists() and trace.read_bytes() == baseline_trace.read_bytes()
                result.update(byte_equal=same, exit_code=0 if same else 1)
                if same:
                    result['trace'] = trace_summary(trace.read_bytes())
                row(name, 3, result)
            for name, item in BRIDGE_CASES:
                row(name, item, execute(current_build['binary'], [name], out / (name + '.log')))

    if args.only in ('both', 'host'):
        host_build, boundaries['host'] = compile_host(source, repo, out / 'current-host')
        compilations.append(host_build)
        if host_build['exit_code']:
            row('host-fixture-compiles', 'prerequisite', {'exit_code': 1, 'output': 'See current-host/compile.log; E5 is not acceptable without host fixture'})
        else:
            layout_run = execute(host_build['binary'], ['layout'], out / 'current-host/layout.log')
            if not layout_run['exit_code'] and layout_run['output'].startswith('LAYOUT '):
                host_layout = json.loads(layout_run['output'][len('LAYOUT '):])
            else:
                row('host-layout-observation', 'prerequisite', layout_run)
            for name, item in HOST_CASES:
                row(name, item, execute(host_build['binary'], [name], out / (name + '.log')))
    report = {
        'item': 'E5', 'revision': revision, 'baseline_revision': baseline_revision,
        'passed': bool(rows) and all(row['exit_code'] == 0 for row in rows),
        'passed_cases': sum(row['exit_code'] == 0 for row in rows), 'case_count': len(rows),
        'cases': rows, 'compilations': compilations, 'replaced_boundary_methods': boundaries,
        'production_sha256': {path: digest(data) for path, data in source.items()},
        'preserved_bridge_body_sha256': unchanged_methods(source, 'tools/dx9-x86/bridge.h', (
            '    bool Ensure(', '    bool DrainControl(', '    bool Control(', '    bool Present(', '    bool Answer(', '    void Drop(')),
        'preserved_host_body_sha256': unchanged_methods(source, 'tools/dx9-x86/host.cpp', (
            '    bool Frame(', '    bool WaitGameFence(', '    Result TakeGameFence(', '    bool Hello(',
            '    int Run(', '    bool Reply(', '    bool CompleteFrame(', '    bool ResumeFrame(',
            '    void DecodeDepth(', '    void Release(')),
        'production_exchange_included': True, 'production_hostprogress_included': True,
        'new_progress_wrapper': False, 'sanitizers': ['address', 'undefined'],
        'host_layout': host_layout,
        'source_locations': [
            source_location(source, 'tools/dx9-x86/host.cpp', '    std::optional<LifecycleFrame> lifecycle;'),
            source_location(source, 'tools/dx9-x86/host.cpp', '    bool WaitGameFence('),
            source_location(source, 'tools/dx9-x86/dx9_wire.h', 'struct LifecycleFrame\n'),
            source_location(source, 'tools/dx9-x86/dx9_wire.h', '#pragma pack(push, 1)'),
        ],
        'windows_executed': False, 'gpu_executed': False,
        'clock': 'deterministic Win32 boundary ticks, no wall-clock GPU measurement',
    }
    (out / 'results.json').write_text(json.dumps(report, default=str, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('item', 'passed', 'passed_cases', 'case_count')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

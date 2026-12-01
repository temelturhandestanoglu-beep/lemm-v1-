#!/usr/bin/env python3
"""Run A5 summary cases with actual Measure, Recorder and Frame telemetry bodies."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from test_measure114 import sha, stubs

BASE = 'b885f390ef6a8266ad364555c2e809855eb46ef7'
ROUTE_BASE = '29b74c1350d7185b5971d9c05a7f63358d16cf8a'
MEASURE = 'OptiScaler/telemetry/LemmylevniMeasure.cpp'
FRAME = 'OptiScaler/dlssnr/amd/PresentExperimental.h'
RESOURCE = 'OptiScaler/resource.h'
DX11 = 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp'
DEPTH = 'OptiScaler/with_dx12/dx11_depth_crossing.h'
DX9 = 'OptiScaler/with_dx12/dx9_with_dx12.cpp'
OVERLAY = 'OptiScaler/menu/menu_overlay_dx.cpp'
UTIL = 'OptiScaler/Util.cpp'
HEADERS = ('LemmylevniMeasure.h', 'MfgTelemetry.h', 'GpuTimingPlan.h', 'ModelIdentity.h')
CASES = ('unknown_multiplier', 'game_fps_mean', 'game_fps_equal_counts',
         'game_fps_no_valid_sample', 'build_version', 'fg_gpu_only',
         'native_nr', 'native_nr_zero', 'fg_gpu_rejections', 'fg_gpu_window_reset',
         'native_dx12_no_fg_gpu', 'non_host_dx11_fg', 'direct_dx9_no_fg_gpu')


def fragment(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


def statement(source, start):
    # All extracted statements contain only the call and its setup arguments.
    # The Render->Frame invocation contains one lambda with an inner semicolon.
    first = source.index(start)
    depth = 0
    for pos in range(first, len(source)):
        char = source[pos]
        depth += (char == '(') - (char == ')')
        if char == ';' and depth == 0:
            return source[first:pos + 1]
    raise ValueError('Unterminated production call: ' + start)


def route_fragments(build):
    frame, dx11, depth, dx9, overlay, util = [(build / p).read_text() for p in (FRAME, DX11, DEPTH, DX9, OVERLAY, UTIL)]
    frame_signature = fragment(frame, '    bool Frame(ID3D12Resource* back,', '\n    {')
    render_signature = fragment(frame, 'inline bool Render(IDXGISwapChain* sc,', '\n{')
    timing_marker = '        telemetrySource = source;'
    timing = fragment(frame[frame.index(frame_signature):],
                      '        namespace Telemetry = Lemmylevni::Telemetry;', timing_marker) + timing_marker
    return {
        'FRAME_SIGNATURE': frame_signature,
        'FRAME_TELEMETRY': timing,
        'RENDER_SIGNATURE': render_signature,
        'RENDER_TO_FRAME': statement(frame[frame.index(render_signature):],
                                     '        context->Frame(frame, D3D12_RESOURCE_STATE_PRESENT,'),
        'DX11_CALL': statement(dx11, 'return AmdPresentExperimental::Render(_fgSwapChain,'),
        'DX9_CALL': statement(dx9, 'const bool ready = (neural || wantGuides) && AmdPresentExperimental::Render('),
        'NATIVE_CALL': statement(overlay, 'ready = AmdPresentExperimental::Render(fgSwapChain,'),
        'BRIDGE_HOST': fragment(depth, 'static bool BridgeHost()', '\n'),
        'IS_DX9_HOST': fragment(util, 'bool Util::IsDx9BridgeHost()', '\n}') + '\n}',
    }


def run(repo, out, compiler, baseline=None):
    out.mkdir(parents=True)
    report = {'passed': False, 'revision': baseline or 'working-tree', 'source_sha256': {},
              'compile': [], 'cases': [], 'hardware_gpu_executed': False,
              'windows_executed': False, 'game_executed': False,
              'boundaries': ['completed query values and timestamp', 'D3D device initialization and caller argument objects',
                             'Render setup up to actual Frame handoff', 'platform case-insensitive executable name comparison',
                             'CPU clock', 'Config storage', 'guide status', 'executable path', 'log sink']}
    def git(*args):
        return subprocess.check_output(['git', '-C', str(repo), *args])

    def source(name):
        return git('show', baseline + ':' + name) if baseline else (repo / name).read_bytes()

    try:
        revision = baseline or 'HEAD'
        report['commit'] = git('rev-parse', revision).decode().strip()
        report['tree'] = git('rev-parse', revision + '^{tree}').decode().strip()
        with tempfile.TemporaryDirectory(prefix='measure-summary116-') as temp:
            build = Path(temp)
            inputs = (MEASURE, FRAME, RESOURCE, DX11, DEPTH, DX9, OVERLAY, UTIL, 'OptiScaler/LogFilePath.h',
                      'OptiScaler/Config.h', 'OptiScaler/State.h',
                      'OptiScaler/dlssnr/amd/LegacyGuideSafety.h', 'OptiScaler/framegen/lifecycle/FrameBundle.h',
                      'OptiScaler/dlssnr/backend/LegacyFrameHistory.h',
                      'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h',
                      *('OptiScaler/telemetry/' + name for name in HEADERS))
            for name in inputs:
                path = build / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source(name))
                report['source_sha256'][name] = sha(path)
            boundary, _ = stubs(build, build)
            template_path = Path(__file__).with_name('measure_summary116.cpp.in')
            unit_template = template_path.read_text().replace('@@MEASURE_CPP@@', str(build / MEASURE))
            fragments = route_fragments(build)
            report['production_fragments_sha256'] = {}
            for name, body in fragments.items():
                marker = f'// @@{name}@@'
                if unit_template.count(marker) != 1:
                    raise ValueError('Missing or duplicate production test marker: ' + marker)
                unit_template = unit_template.replace(marker, body)
                report['production_fragments_sha256'][name] = hashlib.sha256(body.encode()).hexdigest()
            report['fixture_sha256'] = {template_path.name: sha(template_path), Path(__file__).name: sha(__file__)}
            report['compiled_boundaries_sha256'] = {str(p.relative_to(build)): sha(p) for p in boundary.rglob('*.h')}
            version_path = build / RESOURCE
            version_text = version_path.read_text()
            pattern = r'(?m)^(#define VER_FORK_VERSION )"([^"]+)"$'
            version = re.search(pattern, version_text).group(2)
            flags = [compiler, '-std=c++20', '-pthread', '-O0', '-g0', '-fsanitize=undefined',
                     '-fno-sanitize-recover=all', '-I' + str(boundary), '-I' + str(build / 'OptiScaler'),
                     '-I' + str(repo / 'external/magic_enum/include/magic_enum'),
                     '-I' + str(repo / 'external/spdlog/include/spdlog/fmt/bundled')]
            for label, expected, cases in (('resource', version, CASES),
                                           ('alternate-resource', '7.8.9', ('build_version',))):
                if label == 'alternate-resource':
                    substituted, count = re.subn(pattern, r'\g<1>"7.8.9"', version_text)
                    if count != 1:
                        raise RuntimeError('expected one fork resource definition for alternate-header control')
                    version_path.write_text(substituted)
                cpp, binary = build / (label + '.cpp'), build / label
                cpp.write_text(unit_template.replace('@@EXPECTED_FORK@@', expected))
                command = [*flags, str(cpp), '-o', str(binary)]
                built = subprocess.run(command, cwd=repo, capture_output=True, timeout=120)
                log = out / (label + '-compile.log')
                log.write_bytes(built.stdout + built.stderr)
                report['compile'].append({'label': label, 'command': command, 'exit_code': built.returncode,
                                          'log': log.name, 'header_sha256': sha(version_path),
                                          'generated_unit_sha256': sha(cpp)})
                if built.returncode:
                    continue
                for case in cases:
                    command = [str(binary), case, str(out / 'files' / label / case)]
                    result = subprocess.run(command, cwd=repo, capture_output=True, timeout=20)
                    log = out / (label + '-' + case + '.log')
                    log.write_bytes(result.stdout + result.stderr)
                    report['cases'].append({'label': label, 'case': case, 'exit_code': result.returncode,
                                            'command': command, 'log': log.name, 'sha256': sha(log)})
                    print(label, case, result.returncode, flush=True)
    finally:
        report['executable_artifacts_removed'] = True
        report['passed'] = (len(report['cases']) == len(CASES) + 1
                            and all(row['exit_code'] == 0 for row in report['cases']))
        (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not report['passed'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--compiler', default='c++')
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument('--baseline', action='store_const', const=BASE)
    baseline.add_argument('--route-baseline', dest='baseline', action='store_const', const=ROUTE_BASE)
    args = parser.parse_args()
    return run(args.repo.resolve(), args.out.resolve(), args.compiler, args.baseline)


if __name__ == '__main__':
    raise SystemExit(main())

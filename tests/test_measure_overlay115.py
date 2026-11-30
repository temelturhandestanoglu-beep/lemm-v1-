#!/usr/bin/env python3
"""M1: exercise real MenuCommon timing, Measure, Stall, Recorder and C2 output.

The ddf833d7 reference is always read with git show. Its overlay deadline case
must reproduce the old failure. Current behavioral assertions never change for
RED: the same cases must finish, emit seven lines and a file, and call the real
Measure::Present exactly once per frame. GCC entry instrumentation sees even a
second call at the same timestamp, which interval-count assertions would miss.

Config/State storage, clock, native input and Windows module pinning are the CPU
boundaries. The real Measure.cpp, Stall header, Recorder, four ImGui units and
unchanged source method bodies are compiled. No production algorithm is copied
into a substitute implementation, and this command never changes source files.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys

BASE = 'ddf833d7b8026c82d683fbb6d6852174d90c1675'
BASE_TREE = 'e3af139eb445edd895581c95d68dccfac86e5bbe'
MENU = 'OptiScaler/menu/menu_common.cpp'
MEASURE = 'OptiScaler/telemetry/LemmylevniMeasure.cpp'
CASES = ('overlay-deadline', 'overlay-frame-once',
         'overlay-off-existing-present', 'overlay-off-no-fg-fallback')
SOURCES = (MENU, MEASURE, 'OptiScaler/menu/menu_common.h', 'OptiScaler/Config.h',
           'OptiScaler/State.h', 'OptiScaler/menu/LemmylevniStall.h',
           'OptiScaler/menu/PresentRateMeter.h', 'OptiScaler/diagnostics/TrySnapshot.h',
           'OptiScaler/telemetry/LemmylevniMeasure.h', 'OptiScaler/telemetry/MfgTelemetry.h',
           'OptiScaler/LogFilePath.h', 'OptiScaler/menu/MfgTelemetryMenu.h',
           'tests/test_measure114.py', 'tests/measure114.cpp.in',
           'tests/test_measure_experimental115.py')


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('Fixture boundary changed: ' + old[:100])
    return text.replace(old, new, 1)


def declaration(text, name):
    result = re.search(r'^\s*[^\n;]*\b' + re.escape(name) + r'\b[^\n;]*;', text, re.M)
    if result is None:
        raise RuntimeError('Actual storage declaration missing: ' + name)
    return result.group().strip()


def boundaries(repo, build, c2):
    target, _ = c2.stubs(repo, build)
    config = (repo/'OptiScaler/Config.h').read_text()
    extra = '\n'.join(declaration(config, name) for name in ('OverlayMenu', 'DlssNrEnabled'))
    header = target/'Config.h'
    header.write_text(replace_once(header.read_text(), 'struct Config {', 'struct Config {\n' + extra))
    state = (repo/'OptiScaler/State.h').read_text()
    fields = '\n'.join(declaration(state, name) for name in
                       ('activeFgInput', 'activeFgOutput', 'activeFgNvngx',
                        'activeFgNvngxCustom', 'currentFeature', 'frameTimes'))
    (target/'State.h').write_text('#pragma once\n#include <Config.h>\n#include <deque>\n'
        'struct IFeature;\n' + c2.block(state, 'enum class FGInput :') + ';\nstruct State {\n'
        + fields + '\nstatic State& Instance(){static State value;return value;}\n};\n')
    return target


def method_parts(source, header, block):
    return {
        '@@MENU_STORAGE@@': '\n'.join(declaration(header, name) for name in ('_frameCount', '_handle')),
        '@@TIMING_STORAGE@@': '\n'.join(declaration(source, name) for name in ('lastTime', 'lastFrameTime')),
        '@@VERSION_CONTEXT@@': block(source, 'struct VersionCheckStatus') + ';',
        '@@RENDER_CONTEXT@@': block(source, 'struct MenuCommon::RenderMenuContext') + ';',
        '@@FG_FRAME_TIME@@': block(source, 'static double FGOutputFrameTime('),
        '@@MENU_PRESENT@@': block(source, 'void MenuCommon::Present()'),
        '@@UPDATE_RENDER_TIMING@@': block(source, 'void MenuCommon::UpdateRenderTiming('),
    }


def render(template, helper, measure, parts):
    for key, value in parts.items():
        helper = replace_once(helper, key, value)
    result = replace_once(template, '@@MEASURE_CPP@@', str(measure))
    result = replace_once(result, '#include "pch.h"',
                          '#include "pch.h"\nnamespace Fixture {double clockMs=0.0;}')
    result = replace_once(result, 'double MillisecondsNow(){return 0;}',
                          'double MillisecondsNow(){return Fixture::clockMs;}')
    result = replace_once(result, 'int main(int argc,char** argv){', helper + '\nint main(int argc,char** argv){')
    result = replace_once(result, '        else throw std::runtime_error("unknown fixture case");',
                          '        else if(name.starts_with("overlay-"))Fixture::Overlay(name);\n'
                          '        else throw std::runtime_error("unknown fixture case");')
    result = replace_once(result, '        if(ImGui::GetCurrentContext())ImGui::DestroyContext();',
                          '        Fixture::OverlayEvidence();\n'
                          '        if(ImGui::GetCurrentContext())ImGui::DestroyContext();')
    result = replace_once(result, '}catch(const std::exception& e){std::cerr',
                          '}catch(const std::exception& e){Fixture::OverlayEvidence();std::cerr')
    return result


def evidence(output):
    rows = [json.loads(line[len('M1_EVIDENCE '):]) for line in output.decode().splitlines()
            if line.startswith('M1_EVIDENCE ')]
    if len(rows) != 1:
        raise RuntimeError('Case must emit one actual-state evidence record')
    return rows[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', '--repo', dest='repo', type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--compiler', default='c++')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists() or out.is_relative_to(repo):
        raise RuntimeError('Use a fresh output directory outside the source')
    out.mkdir(parents=True)
    build = out/'build'; build.mkdir()
    e4 = load(repo/'tests/test_measure_experimental115.py', 'm1_e4_fixture')
    c2 = load(repo/'tests/test_measure114.py', 'm1_c2_fixture')
    before = {name: e4.digest((repo/name).read_bytes()) for name in SOURCES}
    report = {
        'schema': 1, 'passed': False, 'baseline_commit': BASE, 'baseline_tree': BASE_TREE,
        'working_head': e4.git(repo, 'rev-parse', 'HEAD').decode().strip(),
        'source_sha256': before, 'compile': [], 'reference_red': {},
        'source_contracts': [], 'cases': [], 'expected_cases': list(CASES),
        'actual_algorithms': ['MenuCommon::Present', 'MenuCommon::UpdateRenderTiming',
                              'LemmylevniMeasure.cpp', 'LemmylevniStall.h', 'Recorder', 'ImGui'],
        'entry_count_method': 'GCC -finstrument-functions; actual Measure::Present / Finish / MenuCommon::Present addresses',
        'cpu_boundaries': ['actual Config/State field declarations with local storage', 'monotonic test clock',
                           'Windows module pin returns false: lifetime watcher not launched',
                           'native input unreachable with null handle', 'GPU type-only declaration'],
        'boundary_algorithms_reimplemented': False,
        'windows_executed': False, 'hardware_gpu_executed': False, 'game_executed': False,
    }

    def run(name, command, timeout=300):
        row, output = e4.execute(command, repo, out/(name+'.log'), timeout)
        row['name'] = name
        return row, output

    try:
        actual_tree = e4.git(repo, 'rev-parse', BASE+'^{tree}').decode().strip()
        if actual_tree != BASE_TREE:
            raise RuntimeError('Reference tree differs from the binding M1 instruction')
        old_menu = e4.git(repo, 'show', BASE+':'+MENU).decode()
        new_menu = (repo/MENU).read_bytes().decode()
        menu_header = (repo/'OptiScaler/menu/menu_common.h').read_bytes().decode()
        old_parts, new_parts = (method_parts(source, menu_header, c2.block) for source in (old_menu, new_menu))
        previous_else = c2.block(old_parts['@@UPDATE_RENDER_TIMING@@'], '\n    else\n')
        current_else = c2.block(new_parts['@@UPDATE_RENDER_TIMING@@'], '\n    else\n')
        for name, old, new in (
            ('overlay_false_else_byte_identical', previous_else, current_else),
            ('existing_present_byte_identical', old_parts['@@MENU_PRESENT@@'], new_parts['@@MENU_PRESENT@@']),
        ):
            report['source_contracts'].append({'case': name, 'passed': old.encode() == new.encode(),
                'reference_sha256': e4.digest(old.encode()), 'current_sha256': e4.digest(new.encode())})
        report['production_methods_sha256'] = {
            label: {name: e4.digest(value.encode()) for name, value in parts.items()}
            for label, parts in (('reference', old_parts), ('current', new_parts))}
        boundary = boundaries(repo, build, c2)
        imgui = repo/'OptiScaler/include/imgui'
        imconfig = build/'imconfig-test.h'
        imconfig.write_text('#include "'+str(imgui/'imconfig.h')+'"\n#undef IMGUI_ENABLE_FREETYPE\n')
        flags = [args.compiler, '-std=c++20', '-pthread', '-O1', '-g0', '-fsanitize=undefined',
                 '-fno-sanitize-recover=all', '-DIMGUI_USER_CONFIG="'+str(imconfig)+'"',
                 '-I'+str(boundary), '-I'+str(repo/'OptiScaler'), '-I'+str(repo/'OptiScaler/include'),
                 '-I'+str(repo/'external/magic_enum/include/magic_enum'),
                 '-I'+str(repo/'external/spdlog/include/spdlog/fmt/bundled')]
        # Only the actual-measure/menu fixture unit needs entry instrumentation.
        # Excluding standard library headers avoids instrumenting unrelated STL
        # internals; none of the production paths are on the exclusion list.
        instrument = ['-finstrument-functions', '-finstrument-functions-exclude-file-list=/usr/include/']
        template = (repo/'tests/measure114.cpp.in').read_text()
        helper = Path(__file__).with_name('measure_overlay115.cpp.in').read_text()
        report['test_helper_sha256'] = e4.digest(helper.encode())
        objects = []
        for name in ('imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets'):
            obj = build/(name+'.o')
            row, _ = run(name+'-compile', [*flags, '-c', imgui/(name+'.cpp'), '-o', obj])
            report['compile'].append(row)
            if row['exit_code']:
                raise RuntimeError('Actual ImGui compilation failed: '+name)
            objects.append(obj)
        for label, menu_parts, product, cases in (
            ('reference', old_parts, e4.git(repo, 'show', BASE+':'+MEASURE), ('overlay-deadline',)),
            ('current', new_parts, (repo/MEASURE).read_bytes(), CASES),
        ):
            measure = e4.materialize_measure(repo, build, label, product)
            unit, obj, binary = build/(label+'.cpp'), build/(label+'.o'), build/label
            unit.write_text(render(template, helper, measure, menu_parts))
            row, _ = run(label+'-compile', [*flags, *instrument, '-c', unit, '-o', obj])
            report['compile'].append(row)
            if row['exit_code']:
                raise RuntimeError('Actual Measure/menu/Stall compilation failed: '+label)
            row, _ = run(label+'-link', [*flags, obj, *objects, '-o', binary])
            report['compile'].append(row)
            if row['exit_code']:
                raise RuntimeError('Actual Measure/menu/Stall link failed: '+label)
            for case in cases:
                row, output = run(label+'-'+case, [binary, case, out/'cases'/label/case], 30)
                row.update(case=case, passed=row['exit_code'] == 0, evidence=evidence(output))
                if label == 'reference':
                    observed = row['evidence']
                    row['expected_failure_reproduced'] = (
                        row['exit_code'] == 1 and b'measurement remained active after finish' in output
                        and observed['frames'] == 3593 and observed['active']
                        and observed['active_before_deadline'] and observed['summary_empty']
                        and observed['summary_lines'] == 0 and observed['summary_files'] == 0
                        and observed['measure_entries'] == 0 and observed['finish_entries'] == 0)
                    report['reference_red'] = row
                else:
                    report['cases'].append(row)
        report['passed'] = (report['reference_red'].get('expected_failure_reproduced', False)
                            and all(row['passed'] for row in report['source_contracts'])
                            and len(report['cases']) == len(CASES)
                            and all(row['passed'] for row in report['cases']))
    except Exception as error:
        report['error'] = str(error)
    finally:
        report['source_unchanged'] = all((repo/name).is_file() and e4.digest((repo/name).read_bytes()) == value
                                         for name, value in before.items())
        report['passed'] = report['passed'] and report['source_unchanged']
        report['behavioral_passed'] = sum(row['passed'] for row in report['cases'])
        report['behavioral_failed'] = sum(not row['passed'] for row in report['cases'])
        report['behavioral_not_executed'] = len(CASES)-len(report['cases'])
        report['source_contracts_passed'] = sum(row['passed'] for row in report['source_contracts'])
        report['current_total_passed'] = report['behavioral_passed']+report['source_contracts_passed']
        report['current_total_expected'] = len(CASES)+2
        shutil.rmtree(build)
        payload = (json.dumps(report, ensure_ascii=False, indent=2)+'\n').encode()
        if len(payload) >= 200_000:
            raise RuntimeError('JSON evidence exceeds 200 KB')
        (out/'results.json').write_bytes(payload)
        size = sum(path.stat().st_size for path in out.rglob('*') if path.is_file())
        if size > 2_000_000:
            raise RuntimeError('M1 evidence exceeds 2 MB')
        print(json.dumps({key: report.get(key) for key in
              ('passed', 'behavioral_passed', 'behavioral_failed', 'behavioral_not_executed',
               'source_contracts_passed', 'source_unchanged', 'error')}, ensure_ascii=False))
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())

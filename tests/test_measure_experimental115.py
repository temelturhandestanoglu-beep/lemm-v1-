#!/usr/bin/env python3
"""E4 exact settings summary plus real C2 measurement/Recorder/ImGui equality.

Builds the unchanged baseline and current Measure.cpp against the same actual
Recorder/ImGui and Config declarations. Only Config storage, OS paths and log
sinks are the existing C2 boundaries. Legacy C2 cases use their source-version
summary contract; E4 cases always require the new literal summary line, so a
pre-E4 source compiles and fails for missing output instead of missing fields.
No summary, statistics, counter-delta or telemetry algorithm is recreated.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys

BASE = '9ae86940869b3f30f6a79b954d5558e576a3ef60'
PRODUCT = 'OptiScaler/telemetry/LemmylevniMeasure.cpp'
MEASURE_H = 'OptiScaler/telemetry/LemmylevniMeasure.h'
CONFIG_H, CONFIG_CPP = 'OptiScaler/Config.h', 'OptiScaler/Config.cpp'
RESOURCE = 'OptiScaler/resource.h'
EXPERIMENTAL = ('experimental-default', 'experimental-configured-deltas',
                'experimental-disabled-ffx-count', 'experimental-upper-limits',
                'experimental-rounding-low', 'experimental-finish-time-settings',
                'experimental-dxgi-on')
SHARED = ('OptiScaler/telemetry/MfgTelemetry.h', 'OptiScaler/LogFilePath.h',
          'OptiScaler/menu/MfgTelemetryMenu.h', 'OptiScaler/dlssnr/amd/LegacyGuideSafety.h',
          'OptiScaler/include/imgui/imgui.cpp', 'OptiScaler/include/imgui/imgui_draw.cpp',
          'OptiScaler/include/imgui/imgui_tables.cpp', 'OptiScaler/include/imgui/imgui_widgets.cpp')
SOURCES = (PRODUCT, MEASURE_H, CONFIG_H, CONFIG_CPP, RESOURCE) + SHARED


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def load_c2():
    path = Path(__file__).with_name('test_measure114.py')
    spec = importlib.util.spec_from_file_location('e4_c2_fixture', path)
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


def resource_version(data):
    return re.search(rb'(?m)^#define VER_FORK_VERSION "([^"]+)"$', data).group(1).decode()


def contracts(repo, baseline, without_dxgi, block):
    current = (repo/PRODUCT).read_text()
    previous = git(repo, 'show', baseline+':'+PRODUCT).decode()
    config, config_cpp = (repo/CONFIG_H).read_text(), (repo/CONFIG_CPP).read_text()
    records = []

    def check(name, fn):
        try:
            detail = fn(); records.append({'case': name, 'passed': True, 'details': detail})
        except (AssertionError, ValueError) as error:
            records.append({'case': name, 'passed': False, 'error': str(error)})

    def format_contract():
        assert '#include <resource.h>' in current, 'Required build resource include is absent'
        assert '"Lemmylevni " VER_FORK_VERSION " ölçüm — "' in current, 'Title does not use the fork resource version'
        assert '"atlanan (100 ms sınırı) "' not in current, 'Fixed 100 ms label is still present'
        assert '" | atlanan (süre sınırı) "' in current, 'Configurable-duration label is absent'
        start = current.index('text << "Deneysel: F5 eşik %"')
        assert current.index('<< "\\nSTALL: "') < start < current.index('lastSummary = text.str();'), 'Experimental line must follow STALL and precede publishing'
        assert current.count('text << "Deneysel: F5 eşik %"') == 1, 'Experimental line duplicated'
        return {'title': resource_version((repo/RESOURCE).read_bytes()), 'summary_lines': 7, 'duration_label': 'süre sınırı'}

    def dxgi_contract():
        if without_dxgi:
            assert 'DxgiX86SharedFence' not in config and 'DxgiX86SharedFence' not in config_cpp, 'Explicit E5 cleanup must remove Config storage/read/write'
            assert 'DxgiX86SharedFence' not in current and '| DX11-32 fence ' not in current, 'Explicit E5 cleanup must remove summary suffix'
            return {'policy': 'removed', 'field_read_save_and_suffix_absent': True}
        assert re.search(r'CustomOptional<bool>\s+DxgiX86SharedFence\s*\{\s*false\s*\};', config), 'E4 default-false Config field is absent'
        read = 'DxgiX86SharedFence.set_from_config(readBool("DxgiX86", "SharedFence"));'
        save = 'ini.SetValue("DxgiX86", "SharedFence", GetBoolValue(Instance()->DxgiX86SharedFence.value_for_config()).c_str());'
        compact = lambda text: re.sub(r'\s+', '', text)
        assert compact(config_cpp).count(compact(read)) == 1, 'DXGI Config read must occur exactly once'
        assert compact(config_cpp).count(compact(save)) == 1, 'DXGI Config save must occur exactly once'
        assert '| DX11-32 fence ' in current, 'Required DXGI suffix is absent'
        return {'policy': 'required', 'default': False, 'read_sites': 1, 'save_sites': 1}

    def algorithms():
        markers = ('Statistics Analyze(', 'std::string MetricText(', 'std::string LastSummary(')
        for marker in markers:
            assert block(current, marker) == block(previous, marker), 'Existing production algorithm changed: '+marker
        start = block(current, 'void Start(')
        reset = block(start, '{\n        std::lock_guard lock(Detail::fgGpuMutex);') + '\n    Detail::gameFps = {};'
        before_start = block(previous, 'void Start(')
        assert start.replace(reset, 'Detail::startMs = Detail::lastMs = nowMs;', 1) == before_start, 'Start changed outside A5 window reset'
        before_present = block(previous, 'void Present(')
        existing_present = before_present[:before_present.index('    if (nowMs - Detail::startMs >= 60000)')]
        present = block(current, 'void Present(')
        assert present.startswith(existing_present), 'Present changed before A5 sampling/deadline'
        assert present.count('Detail::Finish(nowMs)') == 1 and 'if (elapsed >= Detail::DurationMs)' in present, 'Present finish rule changed'
        assert 'constexpr double DurationMs = 60000;' in current, '60 s deadline changed'
        return {'verbatim_methods': list(markers), 'start_diff': 'A5 reset only', 'present_diff': 'A5 sampling/deadline only',
                'runtime_equality_covers': 'actual summary data, raw metrics, interval hash, first nine counters, log/file/Recorder restoration'}

    for name, fn in (('title_label_and_summary_position', format_contract),
                     ('dxgi_config_and_suffix_policy', dxgi_contract), ('existing_algorithms_unchanged', algorithms)):
        check(name, fn)
    return records


def normalize(output, case, version, a5):
    """Assert exact A5 presentation fields before comparing all unrelated bytes."""
    result = []
    has_game_fps = case in ('deadline_false', 'deadline_true', 'menu_start_false', 'menu_start_true', 'dx9host_fallback')
    game_fps = '6.7' if has_game_fps else 'bilinmiyor'
    for line in output.decode('utf-8', errors='strict').splitlines(keepends=True):
        if line.startswith('Deneysel: '):
            continue
        if line.startswith('Lemmylevni '):
            title = f'Lemmylevni {version} ölçüm — '
            if not line.startswith(title):
                raise RuntimeError(f'{case}: expected actual measurement title {title!r}')
            line = 'Lemmylevni <fork-version> ölçüm — ' + line[len(title):]
            line, count = re.subn(r' — \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} — 60 sn', ' — <wall-clock> — 60 sn', line)
            if count != 1:
                raise RuntimeError('Unrecognized actual measurement date header')
        if line.startswith('FG: '):
            expected = (f' bilinmiyor | oyun FPS ort {game_fps} | SDK oranı ' if a5
                        else f' bilinmiyorx | oyun FPS {game_fps} | SDK oranı ')
            if line.count(expected) != 1:
                raise RuntimeError(f'{case}: expected FG field {expected!r}, got {line!r}')
            line = line.replace(expected, f' bilinmiyor | oyun FPS {game_fps} | SDK oranı ', 1)
        if line.startswith('NR: '):
            if ' | NR ms bilinmiyor |' not in line:
                raise RuntimeError(f'{case}: expected unknown normal NR without FG-GPU input')
            line = line.replace('atlanan (100 ms sınırı)', 'atlanan (süre sınırı)')
        if line.startswith('STALL: ') and a5:
            # 1.1.7.2 appends XeMFG SetEnabled failure/recovery and ANR guide pause counts to the STALL line.
            line, count = re.subn(r' \| XeMFG SetEnabled hatası 0 / kurtarılan 0 \| ANR kılavuz duraklaması 0(?=\n|$)', '', line)
            if count != 1:
                raise RuntimeError(f'{case}: expected the 1.1.7.2 STALL counters (all zero), got {line!r}')
        result.append(line)
    return ''.join(result).encode()


def no_core():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def execute(command, repo, log, timeout=300):
    result = subprocess.run([str(v) for v in command], cwd=repo, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=timeout, preexec_fn=no_core)
    if len(result.stdout) >= 200_000:
        raise RuntimeError('Fixture output exceeds the 200 KB evidence budget: '+log.name)
    log.write_bytes(result.stdout)
    return {'exit_code': result.returncode, 'log': log.name, 'sha256': digest(result.stdout)}, result.stdout


def render(template, helper, measure, config, header, without_dxgi):
    defines = {
        'E4_HAVE_GL_FIELD': int(bool(re.search(r'CustomOptional<int>\s+GlFgInputWaitMs\b', config))),
        'E4_HAVE_DXGI_FIELD': int(bool(re.search(r'CustomOptional<bool>\s+DxgiX86SharedFence\b', config))),
        'E4_HAVE_GL_COUNTERS': int('GlInputWait' in header and 'GlInputLate' in header),
        'E4_WITHOUT_DXGI_FENCE': int(without_dxgi),
    }
    unit = ''.join('#define '+key+' '+str(value)+'\n' for key, value in defines.items())
    unit += template.replace('@@MEASURE_CPP@@', str(measure))
    if unit.count('int main(int argc,char** argv){') != 1:
        raise RuntimeError('Existing C2 main boundary changed')
    unit = unit.replace('int main(int argc,char** argv){', helper+'\nint main(int argc,char** argv){')
    needle = '        else throw std::runtime_error("unknown fixture case");'
    if unit.count(needle) != 1:
        raise RuntimeError('Existing C2 case dispatch boundary changed')
    unit = unit.replace(needle, '        else if(name.starts_with("experimental-"))Fixture::Experimental(name);\n'+needle)
    needle = '        if(ImGui::GetCurrentContext())ImGui::DestroyContext();'
    if unit.count(needle) != 1:
        raise RuntimeError('Existing C2 completion boundary changed')
    unit = unit.replace(needle, '        Fixture::EmitEvidence();\n'+needle)
    return unit, defines


def materialize_measure(repo, build, label, source):
    # Preserve exact production source bytes and its include layout. Shared
    # headers are symlinks to the actual working-tree files, including appended
    # E3 counter declarations; both binaries use precisely the same headers.
    target = build/(label+'-production')/'telemetry'
    target.mkdir(parents=True)
    for header in (repo/'OptiScaler/telemetry').glob('*.h'):
        (target/header.name).symlink_to(header)
    (target.parent/'LogFilePath.h').symlink_to(repo/'OptiScaler/LogFilePath.h')
    result = target/'LemmylevniMeasure.cpp'
    result.write_bytes(source)
    assert result.read_bytes() == source
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', default=BASE)
    parser.add_argument('--compiler', default='c++')
    parser.add_argument('--without-dxgi-fence', action='store_true',
                        help='Explicit E5 rollback acceptance: require Config field/read/write/suffix to be absent')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists() or out.is_relative_to(repo):
        raise RuntimeError('Use a fresh output directory outside the source')
    out.mkdir(parents=True); build = out/'build'; build.mkdir()
    c2 = load_c2()
    before = {name: digest((repo/name).read_bytes()) for name in SOURCES}
    old_source = git(repo, 'show', args.baseline+':'+PRODUCT)
    new_source = (repo/PRODUCT).read_bytes()
    config, header = (repo/CONFIG_H).read_text(), (repo/MEASURE_H).read_text()
    old_template = git(repo, 'show', args.baseline+':tests/measure114.cpp.in').decode()
    current_template = Path(__file__).with_name('measure114.cpp.in').read_text()
    has_experimental_output = 'text << "Deneysel: F5 eşik %"' in new_source.decode()
    # Keep legacy assertions appropriate for the source version during RED.
    # New E4 cases unconditionally demand the exact new line after real Finish.
    if not has_experimental_output:
        current_template = old_template
    helper = Path(__file__).with_name('measure_experimental115.cpp.in').read_text()
    experimental_cases = tuple(name for name in EXPERIMENTAL if not (args.without_dxgi_fence and name == 'experimental-dxgi-on'))
    report = {
        'schema': 1, 'passed': False, 'baseline_commit': args.baseline,
        'working_head': git(repo, 'rev-parse', 'HEAD').decode().strip(),
        'dxgi_fence_policy': 'removed' if args.without_dxgi_fence else 'required',
        'source_contracts': contracts(repo, args.baseline, args.without_dxgi_fence, c2.block),
        'shared_production': [{'path': name, 'matches': (repo/name).read_bytes() == git(repo, 'show', args.baseline+':'+name)} for name in SHARED],
        'compile': [], 'baseline': {'cases': []}, 'current': {'cases': []},
        'experimental_cases': [], 'closed_comparisons': [], 'source_sha256': before,
        'expected_legacy_cases': list(c2.CASES), 'expected_experimental_cases': list(experimental_cases),
        'normalization': ['exact source fork versions', 'header wall-clock date only',
                          'NR label 100 ms sınırı to süre sınırı', 'one experimental summary/log line',
                          'exact legacy unknown multiplier suffix and exact per-case game FPS presentation',
                          '1.1.7.2 STALL counters (XeMFG/ANR, asserted zero)'],
        'raw_measurement_values_normalized': False,
        'actual_measure_cpp_bytes_unchanged': True,
        'shared_headers': 'Both binaries use actual working-tree headers; only Measure.cpp and version-specific C2 output contracts differ',
        'boundary_algorithms_reimplemented': False,
        'windows_executed': False, 'hardware_gpu_executed': False, 'game_executed': False,
    }
    try:
        boundary, _ = c2.stubs(repo, build)
        if 'F5ConfidenceEnterPercent' not in (boundary/'Config.h').read_text():
            raise RuntimeError('C2 boundary must extract existing real experimental Config fields; use the supplied test_measure114.py update')
        imgui = repo/'OptiScaler/include/imgui'
        imconfig = build/'imconfig-test.h'
        imconfig.write_text('#include "'+str(imgui/'imconfig.h')+'"\n#undef IMGUI_ENABLE_FREETYPE\n')
        flags = [args.compiler, '-std=c++20', '-pthread', '-O1', '-g0', '-fsanitize=undefined',
                 '-fno-sanitize-recover=all', '-DIMGUI_USER_CONFIG="'+str(imconfig)+'"',
                 '-I'+str(boundary), '-I'+str(repo/'OptiScaler'), '-I'+str(repo/'OptiScaler/include'),
                 '-I'+str(repo/'external/magic_enum/include/magic_enum'),
                 '-I'+str(repo/'external/spdlog/include/spdlog/fmt/bundled')]
        objects = []
        for name in ('imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets'):
            obj = build/(name+'.o')
            row, _ = execute([*flags, '-c', imgui/(name+'.cpp'), '-o', obj], repo, out/(name+'-compile.log'))
            row['name'] = name; report['compile'].append(row)
            print(name, row['exit_code'], flush=True)
            if row['exit_code']:
                raise RuntimeError('Actual ImGui compile failed: '+name)
            objects.append(obj)
        outputs = {}
        for label, product, template, cases in (
                ('baseline', old_source, old_template, c2.CASES),
                ('current', new_source, current_template, c2.CASES+experimental_cases)):
            measure = materialize_measure(repo, build, label, product)
            source, macros = render(template, helper, measure, config, header, args.without_dxgi_fence)
            cpp, obj, binary = build/(label+'.cpp'), build/(label+'.o'), build/label
            cpp.write_text(source)
            report[label]['actual_config_presence'] = macros
            report[label]['production_cpp_sha256'] = digest(product)
            row, _ = execute([*flags, '-c', cpp, '-o', obj], repo, out/(label+'-compile.log'))
            row['name'] = label+'-measure'; report['compile'].append(row)
            print(row['name'], row['exit_code'], flush=True)
            if row['exit_code']:
                raise RuntimeError('Actual production Measure.cpp compile failed: '+label)
            row, _ = execute([*flags, obj, *objects, '-o', binary], repo, out/(label+'-link.log'))
            row['name'] = label+'-link'; report['compile'].append(row)
            if row['exit_code']:
                raise RuntimeError('Actual production Measure/Recorder/ImGui link failed: '+label)
            for case in cases:
                case_out = out/'cases'/label/case
                row, output = execute([binary, case, case_out], repo, out/(label+'-'+case+'.log'), timeout=30)
                row['case'] = case; row['passed'] = row['exit_code'] == 0
                if case in c2.CASES:
                    report[label]['cases'].append(row); outputs[(label, case)] = output
                else:
                    report['experimental_cases'].append(row)
        for case in c2.CASES:
            old, new = outputs[('baseline', case)], outputs[('current', case)]
            old_normal = normalize(old, case, resource_version(git(repo, 'show', args.baseline+':'+RESOURCE)), False)
            new_normal = normalize(new, case, resource_version((repo/RESOURCE).read_bytes()), True)
            report['closed_comparisons'].append({
                'case': case, 'equal': old_normal == new_normal,
                'raw_sha256_before': digest(old), 'raw_sha256_after': digest(new),
                'normalized_sha256_before': digest(old_normal), 'normalized_sha256_after': digest(new_normal)})
        from test_measure_summary116 import run as run_summary
        summary_out = out/'a5'
        summary_status = run_summary(repo, summary_out, args.compiler)
        report['a5'] = {'passed': summary_status == 0, 'result': 'a5/results.json'}
        report['passed'] = (report['a5']['passed'] and all(row['passed'] for row in report['source_contracts']) and
                            all(row['matches'] for row in report['shared_production']) and
                            all(row['passed'] for row in report['baseline']['cases']) and
                            all(row['passed'] for row in report['current']['cases']) and
                            all(row['passed'] for row in report['experimental_cases']) and
                            all(row['equal'] for row in report['closed_comparisons']))
    except Exception as error:
        report['error'] = str(error)
    finally:
        report['source_unchanged'] = all((repo/name).read_bytes() and digest((repo/name).read_bytes()) == value for name, value in before.items())
        report['passed'] = report['passed'] and report['source_unchanged']
        report['legacy_cases_passed'] = sum(row['passed'] for row in report['current']['cases'])
        report['experimental_cases_passed'] = sum(row['passed'] for row in report['experimental_cases'])
        report['closed_equal'] = sum(row['equal'] for row in report['closed_comparisons'])
        (out/'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
        shutil.rmtree(build)
        print(json.dumps({key: report.get(key) for key in ('passed', 'legacy_cases_passed', 'experimental_cases_passed',
                                                         'closed_equal', 'source_unchanged', 'error')}, ensure_ascii=False))
        for row in report['experimental_cases']:
            if not row['passed']:
                print('RED', row['case'], (out/row['log']).read_text().strip().splitlines()[-1])
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())

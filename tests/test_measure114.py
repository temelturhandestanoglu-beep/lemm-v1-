#!/usr/bin/env python3
"""Compile the actual Measure.cpp, Recorder and full ImGui telemetry panel.

Generated boundaries supply only Config storage, OS paths/time and LOG_INFO sink.
No measurement/statistics/menu/Recorder algorithm is reimplemented. A declaration
only syntax check is labelled separately and never counts as behavioral acceptance.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

CASES = ('statistics_600', 'collect_600', 'inactive_no_lock_write', 'deadline_false', 'deadline_true',
         'counter_deltas', 'interval_limit_20000', 'menu_start_false', 'menu_start_true',
         'menu_off_false', 'menu_off_true', 'dx9host_fallback', 'start_active_noop',
         'file_failure_logs_only', 'file_path_resolution')
PRODUCT = 'OptiScaler/telemetry/LemmylevniMeasure.cpp'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def block(text, marker):
    start = text.index(marker); opening = text.index('{', start); end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}'); end += 1
    return text[start:end]


def stubs(repo, out):
    target = out / 'stubs'; target.mkdir()
    header = (repo / 'OptiScaler/Config.h').read_text(); state = (repo / 'OptiScaler/State.h').read_text()
    optional = block(header, 'enum HasDefaultValue') + ';\n' + block(header, 'template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional') + ';\n'
    enums = '\n'.join(block(state, 'enum class ' + name + ' :') + ';' for name in ('FGOutput', 'FGNvngxReplacement'))
    names = ('MfgTelemetryEnabled', 'NrBackend', 'FGOutput', 'FGNvngxReplacement', 'LegacyFlowEngine', 'LemmylevniXeFgPacing', 'LogFileName')
    experimental = ('F5ConfidenceEnterPercent', 'F5ConfidenceExitPercent', 'F5AutoFfxPercent',
                    'NrPresentWaitCapMs', 'NrChromaFidelity', 'GlFgInputWaitMs', 'DxgiX86SharedFence')
    fields = []
    for name in names + experimental:
        found = re.search(r'CustomOptional<[^>]+>\s+' + name + r'\s*\{[^;]+;', header)
        if found is None:
            # Absent fields stay absent: baseline/explicit E5 cleanup never gets
            # invented storage or behavior. Production references must compile.
            if name in experimental:
                continue
            raise RuntimeError('Actual Config declaration missing: ' + name)
        field = found.group()
        if name in ('FGOutput', 'FGNvngxReplacement'):
            field = field.replace('<' + name + '>', '<::' + name + '>').replace(name + '::', '::' + name + '::')
        fields.append(field)
    (target / 'Config.h').write_text('#pragma once\n#include <concepts>\n#include <cstdint>\n#include <filesystem>\n#include <optional>\n#include <string>\n#include <utility>\n' + enums + '\n' + optional + '\nstruct Config {\n' + '\n'.join(fields) + '\nstatic Config* Instance(){static Config value;return &value;}\n};\n')
    (target / 'pch.h').write_text('''#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <numeric>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#define FMT_HEADER_ONLY
#include <format.h>
inline int localtime_s(std::tm* out,const std::time_t* input){return localtime_r(input,out)?0:1;}
namespace Fixture {void Log(std::string text);}
#define LOG_INFO(...) ::Fixture::Log(fmt::format(__VA_ARGS__))
#define LOG_WARN(...) ::Fixture::Log(fmt::format(__VA_ARGS__))
#define LOG_ERROR(...) ::Fixture::Log(fmt::format(__VA_ARGS__))
''')
    (target / 'Util.h').write_text('#pragma once\n#include <filesystem>\nnamespace Util {std::filesystem::path ExePath();double MillisecondsNow();}\n')
    bridge = target / 'dlssnr/amd/AmdBridge.h'; bridge.parent.mkdir(parents=True)
    bridge.write_text('#pragma once\n#include "' + str(repo / 'OptiScaler/dlssnr/amd/LegacyGuideSafety.h') + '"\nnamespace DlssNr::AmdBridge {AmdPresentExperimental::LegacyGuideSafety::Snapshot LegacyGuideStatus();}\n')
    declarations = target / 'measure-declarations.h'
    declarations.write_text('''#pragma once
#include <Config.h>
#include <Util.h>
#include <dlssnr/amd/AmdBridge.h>
#include <telemetry/LemmylevniMeasure.h>
#include <telemetry/MfgTelemetry.h>
namespace Lemmylevni::Measure::Detail {
extern std::mutex mutex;extern double startMs,lastMs;extern std::vector<float> intervalsMs;
extern std::array<std::uint64_t,static_cast<std::size_t>(Counter::Count)> startTotals;
extern bool prevTelemetry;extern std::string lastSummary;extern Telemetry::Snapshot lastTelemetry;
struct Statistics {double averageFps,low1Fps,low01Fps;std::uint64_t stalls;std::array<float,5> longest;std::size_t samples;};
Statistics Analyze(const std::vector<float>&);void Finish(double);
}
namespace Lemmylevni::Logging {std::filesystem::path FilePath(std::filesystem::path,const std::filesystem::path&);}
''')
    return target, declarations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--compiler', default='c++')
    args = parser.parse_args(); repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists() or out.is_relative_to(repo):
        raise RuntimeError('Use a fresh output directory outside the source')
    out.mkdir(parents=True); commands, rows = [], []
    sources = [repo / name for name in (PRODUCT, 'OptiScaler/LogFilePath.h', 'OptiScaler/Logger.cpp', 'OptiScaler/resource.h',
               'OptiScaler/telemetry/LemmylevniMeasure.h', 'OptiScaler/telemetry/MfgTelemetry.h',
               'OptiScaler/menu/MfgTelemetryMenu.h', 'OptiScaler/Config.h', 'OptiScaler/State.h',
               'tests/measure114.cpp.in', 'tests/test_measure114.py')]
    before = {str(p.relative_to(repo)): sha(p) for p in sources if p.is_file()}
    report = dict(passed=False, cases=rows, commands=commands, expected_cases=list(CASES),
                  actual_cpp_present=(repo / PRODUCT).is_file(), windows_executed=False,
                  hardware_gpu_executed=False, game_executed=False,
                  source_sha256=before, boundary_algorithms_reimplemented=False,
                  imgui_scope='Actual four ImGui units and full MfgTelemetryMenu.h; stb test rasterizer, no platform renderer.')
    def run(name, command, timeout=120):
        command = [str(x) for x in command]
        result = subprocess.run(command, cwd=repo, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        log = out / (name + '.log');log.write_text(result.stdout)
        commands.append(dict(name=name, command=command, exit_code=result.returncode, log=log.name, log_sha256=sha(log)))
        print(name, result.returncode, flush=True)
        return result
    try:
        boundary, declarations = stubs(repo, out)
        imgui = repo / 'OptiScaler/include/imgui'; imconfig = out / 'imconfig-test.h'
        imconfig.write_text('#include "' + str(imgui / 'imconfig.h') + '"\n#undef IMGUI_ENABLE_FREETYPE\n')
        flags = [args.compiler, '-std=c++20', '-pthread', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                 '-DIMGUI_USER_CONFIG="' + str(imconfig) + '"', '-I' + str(boundary),
                 '-I' + str(repo / 'OptiScaler'), '-I' + str(repo / 'OptiScaler/include'),
                 '-I' + str(repo / 'external/magic_enum/include/magic_enum'),
                 '-I' + str(repo / 'external/spdlog/include/spdlog/fmt/bundled')]
        template = (repo / 'tests/measure114.cpp.in').read_text()
        syntax = out / 'declaration-only.cpp';syntax.write_text(template.replace('@@MEASURE_CPP@@', str(declarations)))
        result = run('declaration-only-syntax', [*flags, '-fsyntax-only', syntax])
        report['declaration_only_syntax'] = dict(exit_code=result.returncode, behavioral_acceptance=False)
        if result.returncode:
            raise RuntimeError('Fixture syntax failed before production boundary; see declaration-only-syntax.log')
        unit = out / 'measure114.cpp';unit.write_text(template.replace('@@MEASURE_CPP@@', str(repo / PRODUCT)))
        object_file = out / 'measure114.o';result = run('actual-measure-compile', [*flags, '-MMD', '-MF', out / 'measure114.d', '-c', unit, '-o', object_file])
        if result.returncode:
            raise RuntimeError('Actual production Measure.cpp did not compile; no substitute implementation was used')
        objects = [object_file]
        for name in ('imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets'):
            obj = out / (name + '.o')
            if run(name + '-compile', [*flags, '-c', imgui / (name + '.cpp'), '-o', obj]).returncode:
                raise RuntimeError('Actual ImGui compilation failed: ' + name)
            objects.append(obj)
        executable = out / 'measure114'
        if run('actual-measure-link', [*flags, *objects, '-o', executable]).returncode:
            raise RuntimeError('Actual Measure/Recorder/ImGui link failed')
        for name in CASES:
            case_out = out / 'cases' / name
            result = run(name, [executable, name, case_out], timeout=20)
            row = dict(case=name, passed=result.returncode == 0, exit_code=result.returncode)
            for path in case_out.rglob('*.txt'):
                path.read_text(encoding='utf-8', errors='strict')
            rows.append(row)
        report['passed'] = len(rows) == len(CASES) and all(row['passed'] for row in rows)
    except Exception as error:
        report['error'] = str(error)
    finally:
        report['source_unchanged'] = all((repo / name).is_file() and sha(repo / name) == digest for name, digest in before.items())
        report['passed'] = report['passed'] and report['source_unchanged']
        report['cases_passed'] = sum(row['passed'] for row in rows)
        report['cases_failed'] = sum(not row['passed'] for row in rows)
        report['cases_not_executed'] = len(CASES) - len(rows)
        report['fixture_sha256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.suffix in ('.h', '.cpp')}
        (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({key: report.get(key) for key in ('passed', 'actual_cpp_present', 'cases_passed', 'cases_failed', 'cases_not_executed', 'source_unchanged', 'error')}, ensure_ascii=False))
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())

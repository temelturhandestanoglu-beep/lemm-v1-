#!/usr/bin/env python3
"""Execute production compatibility saves, file observation, route gates, and job setting identity.

The Win32 storage and last-write-time APIs are controlled CPU fixtures; the
retirement scheduler is observed at Arm(), without executing GPU release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def production_function(text, marker):
    start = text.index(marker)
    cursor = text.index('{', start)
    depth = 0
    state = 'code'
    while cursor < len(text):
        char = text[cursor]
        nxt = text[cursor:cursor + 2]
        if state == 'line':
            if char == '\n':
                state = 'code'
        elif state == 'block':
            if nxt == '*/':
                state = 'code'
                cursor += 1
        elif state in ('string', 'char'):
            if char == '\\':
                cursor += 1
            elif (state == 'string' and char == '"') or (state == 'char' and char == "'"):
                state = 'code'
        elif nxt in ('//', '/*'):
            state = 'line' if nxt == '//' else 'block'
            cursor += 1
        elif char in ('"', "'"):
            state = 'string' if char == '"' else 'char'
        elif char == '{':
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0:
                return text[start:cursor + 1]
        cursor += 1
    raise ValueError('Unterminated production function: ' + marker)


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
repo = args.repo.resolve()
out = args.out.resolve()
if out.exists() and any(out.iterdir()):
    parser.error('--out must name a new or empty directory')
out.mkdir(parents=True, exist_ok=True)
fixtures = Path(__file__).resolve().parent
paths = {
    'host': 'OptiScaler/dlssnr/backend/LemmylevniControls.cpp',
    'route': 'OptiScaler/dlssnr/backend/MochizukiRouteController.cpp',
    'selector': 'OptiScaler/dlssnr/backend/Selector.cpp',
    'backend': 'OptiScaler/dlssnr/backend/LmxxfBackend.cpp',
    'runtime': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
}
text = {name: (repo / path).read_text() for name, path in paths.items()}
host_functions = '\n'.join(production_function(text['host'], marker) for marker in (
    'uint64_t MenuDocumentEpoch()', 'Options Read()', 'static bool SaveObserved(', 'bool Write(const Options&',
    'bool WriteChanges(', 'bool ReadNativeConfig(', 'bool SaveNativeConfig('))
backend_functions = '\n'.join(production_function(text[key], marker) for key, marker in (
    ('route', 'void Invalidate()'), ('selector', 'void ModelChanged('),
    ('route', 'void MochizukiSelectionChanged()'), ('route', 'void MochizukiSettingsChanged()'),
    ('route', 'void MochizukiLiveSettingsChanged()'),
    ('backend', 'bool LmxxfBackend::Quiescent()'),
    ('backend', 'bool LmxxfBackend::RetireGeneration()'), ('route', 'bool DrainCompatibility()')))
run = production_function(text['route'], 'DWORD WINAPI Run(')
watcher = run[run.index('            std::error_code error;'):run.index('            const auto revision=')]
# Replace only the OS timestamp function. Keep the complete actual observer
# control flow, including content reads, error handling and invalidation.
old_timestamp = 'std::filesystem::last_write_time(path,error)'
if watcher.count(old_timestamp) != 1:
    raise ValueError('Cannot isolate the production filesystem timestamp boundary')
watcher = watcher.replace(old_timestamp, 'stamp_fs::last_write_time(path,error)')
start = text['runtime'].index('s->modelTelemetry.PrepareSettings(')
settings_statement = text['runtime'][start:text['runtime'].index('});', start) + 3]
sources = {
    'mochi_live_settings': (fixtures / 'mochi_live_settings.cpp.in').read_text()
        .replace('@PRODUCTION_BACKEND@', backend_functions)
        .replace('@PRODUCTION_HOST@', host_functions)
        .replace('@PRODUCTION_WATCHER@', watcher),
    'mochi_live_identity': (fixtures / 'mochi_live_identity.cpp.in').read_text()
        .replace('@PRODUCTION_SETTINGS_STATEMENT@', settings_statement),
}
for name, source in sources.items():
    (out / (name + '.cpp')).write_text(source)

# Publication callback runs after the mock filesystem replacement and before
# WindowsOps::Publish returns. This drives watcher-before-notification without
# replacing any production transaction, save or notification function.
stubs = out / 'os-stubs'
stubs.mkdir()
windows = (repo / 'tests/settings-win-stubs/windows.h').read_text()
windows = windows.replace('#include <string>', '#include <string>\n#include <functional>')
windows = windows.replace('namespace fake {inline std::map<std::string,std::string> files;',
    'namespace fake {inline std::function<void()> afterPublish;inline std::map<std::string,std::string> files;')
publish_end = 'fake::ids.erase(path(src));return 1;}'
if windows.count(publish_end) != 2:
    raise ValueError('Cannot isolate both successful mock file-publication boundaries')
windows = windows.replace(publish_end,
    'fake::ids.erase(path(src));if(fake::afterPublish)fake::afterPublish();return 1;}')
(stubs / 'windows.h').write_text(windows)

includes = [stubs, repo, repo / 'OptiScaler/dlssnr/backend',
            repo / 'OptiScaler/dlssnr/backend/mochizuki_runtime']
records = []
for mode, flags in (
    ('ubsan', ['-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all']),
    ('fast', ['-O2', '-ffast-math'])):
    for name in sources:
        target = out / (name + '-' + mode)
        compile_command = ['c++', '-std=c++20', '-pthread', '-Wall', '-Wextra', '-Werror', *flags,
            *['-I' + str(path) for path in includes], str(out / (name + '.cpp')), '-o', str(target)]
        for step, command in (('compile', compile_command), ('run', [str(target)])):
            result = subprocess.run(command, cwd=repo, capture_output=True, text=True)
            label = name + '-' + mode + '-' + step
            (out / (label + '.stdout.log')).write_text(result.stdout)
            (out / (label + '.stderr.log')).write_text(result.stderr)
            record = {'name': label, 'command': command, 'exit_code': result.returncode}
            if step == 'run':
                record['cases'] = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
            records.append(record)
            print(label, result.returncode, flush=True)
            if result.returncode:
                if step == 'run':
                    for case in record['cases']:
                        if not case.get('pass'):
                            print(json.dumps(case), flush=True)
                    print(result.stderr, end='', flush=True)
                else:
                    print(result.stdout + result.stderr, end='', flush=True)
                if step == 'compile':
                    break

source_paths = list(paths.values()) + [
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiLiveSettings.h',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsTransaction.h',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h',
    'OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h',
    'OptiScaler/dlssnr/backend/MochizukiRouteGate.h',
    'OptiScaler/dlssnr/backend/ObservedNrOptions.h',
    'tests/settings-win-stubs/windows.h',
]
(out / 'results.json').write_text(json.dumps({
    'schema': 1, 'commands': records, 'windows_executed': False, 'gpu_executed': False,
    'scope': 'Production transaction, observer, gate, retirement request and settings identity on CPU. '
             'Controlled Win32 storage/timestamps and GPU-release scheduling boundary. No game or driver execution.',
    'source_sha256': {path: hashlib.sha256((repo / path).read_bytes()).hexdigest() for path in source_paths},
    'fixture_sha256': {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in
        (Path(__file__).resolve(), fixtures / 'mochi_live_settings.cpp.in', fixtures / 'mochi_live_identity.cpp.in')},
}, indent=2) + '\n')
sys.exit(int(any(record['exit_code'] for record in records)))

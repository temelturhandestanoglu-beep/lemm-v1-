#!/usr/bin/env python3
"""Execute production semantic settings/profile code under UB checks and product-like fast math."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
out = args.out.resolve()
if out.exists() and any(out.iterdir()):
    parser.error('A new or empty evidence directory is required.')
out.mkdir(parents=True, exist_ok=True)
names = ['mochi110_settings', 'mochi110_removed_models', 'mochi110_native_ini', 'lemmylevni_settings_store', 'lemmylevni_page_reset',
         'lemmylevni_profile_roundtrip', 'mochizuki_named_profiles',
         'mochizuki_profile_transaction', 'mochizuki_result_preset']
records = []
includes = [repo / 'OptiScaler', repo / 'OptiScaler/dlssnr/backend',
            repo / 'OptiScaler/dlssnr/backend/mochizuki_runtime']
def production_function(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

# Keep actual host Read/Write/transaction code, replacing only OS path resolution and the external backend
# notification boundary. The existing fixture exercises complete preference tuples and failed publications.
host = (repo / 'OptiScaler/dlssnr/backend/LemmylevniControls.cpp').read_text()
fixture = out / 'production-host-settings.cpp'
fixture.write_text('''#include "LemmylevniControlsSettings.h"
#include "ObservedNrOptions.h"
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#include "mochizuki_runtime/MochizukiSettingsTransaction.h"
#include "mochizuki_runtime/MochizukiLiveSettings.h"
namespace DlssNr::Backend {enum class Kind {Mochizuki};void ModelChanged(Kind) {} void MochizukiSettingsChanged() noexcept {} void MochizukiLiveSettingsChanged() noexcept {}}
namespace DlssNr::LemmylevniControls {
namespace {ObservedNrOptions observed;std::filesystem::path File(){return "/fixture/dlssnr-amd.ini";}}
''' + '\n'.join(production_function(host, marker) for marker in
    ['Options Read()', 'static bool SaveObserved(', 'bool Write(const Options&', 'bool WriteChanges(']) + '\n}\n')
native_ini = repo / 'third_party/mochizuki/windows/src/ui/nr_ini_edit.hpp'
native_fixture = out / 'production-native-ini.cpp'
native_fixture.write_text((repo / 'tests/mochi110_native_ini.cpp.in').read_text().replace(
    '@PRODUCTION_INI_CLASS@', production_function(native_ini.read_text(), 'class Ini {') + ';'))
for mode, flags in [('ubsan', ['-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all']),
                    ('fast', ['-O2', '-ffast-math'])]:
    for name in names:
        target = out / (name + '-' + mode)
        extra = ['-I' + str(repo / 'tests/settings-win-stubs'), str(fixture)] if name == 'lemmylevni_profile_roundtrip' else []
        source = repo / 'tests' / (name + '.cpp')
        run = [str(target)]
        if name == 'mochi110_native_ini':
            source = native_fixture
            extra = ['-I' + str(repo / 'tests/settings-win-stubs'), '-I' + str(repo / 'third_party/mochizuki/windows/src/core')]
            run.append(str(out / ('native-config-' + mode + '.ini')))
        commands = [['c++', '-std=c++20', '-pthread', '-Wall', '-Wextra', '-Werror', *flags,
                     *['-I' + str(path) for path in includes], str(source), *extra, '-o', str(target)], run]
        for step, command in zip(['compile', 'run'], commands):
            result = subprocess.run(command, cwd=repo, capture_output=True, text=True)
            label = name + '-' + mode + '-' + step
            (out / (label + '.log')).write_text(result.stdout + result.stderr)
            records.append({'name': label, 'command': command, 'exit_code': result.returncode})
            print(label, result.returncode, flush=True)
            if result.returncode:
                break
sources = ['OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h',
           'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsTransaction.h',
           'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiEmbeddedIni.h',
           'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h',
           'OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h',
           'OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h',
           'third_party/mochizuki/windows/src/ui/nr_ini_edit.hpp',
           'tests/mochi110_native_ini.cpp.in', 'tests/mochi110_settings.cpp', 'tests/mochi110_removed_models.cpp']
(out / 'results.json').write_text(json.dumps({'schema': 1, 'commands': records,
    'windows_executed': False, 'gpu_executed': False,
    'scope': 'Actual production settings migration/parser and profile behavior on CPU; controlled file publication failures. No native game evidence.',
    'source_sha256': {name: hashlib.sha256((repo / name).read_bytes()).hexdigest() for name in sources}},
    ensure_ascii=False, indent=2) + '\n')
sys.exit(int(any(record['exit_code'] for record in records)))

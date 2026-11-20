#!/usr/bin/env python3
"""Replay the actual failed Windows TU flags and four real-SDK header configurations.

No platform API is replaced. Outputs are compile-only Windows COFF objects;
the existing complete core build remains the permanent regression gate.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--journal', type=Path, required=True)
args = parser.parse_args()
repo = args.repo.resolve()
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
journal = args.journal.resolve()
entry, = [row for row in json.loads(journal.read_text())
          if row['name'] == 'OptiScaler_dlssnr_backend_LemmylevniControls_cpp']
original_repo = Path(entry['cwd']).parent
original_command = entry['command']
source = repo / 'OptiScaler/dlssnr/backend/LemmylevniControls.cpp'
header = repo / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h'
overlay_index = original_command.index('/clang:-ivfsoverlay') + 1
original_overlay = Path(original_command[overlay_index].removeprefix('/clang:'))
overlay = out / 'windows-header-case.json'
# Reuse the actual Windows case overlay, replacing only the checkout root.
overlay.write_text(original_overlay.read_text().replace(str(original_repo), str(repo)))
command = [arg.replace(str(original_repo), str(repo)) for arg in original_command]
command[overlay_index] = '/clang:' + str(overlay)
object_index, = [i for i, arg in enumerate(command) if arg.startswith('/Fo')]
source_index = command.index('--') + 1
assert Path(command[source_index]) == source
command[object_index] = '/Fo' + str(out / 'LemmylevniControls.obj')
tools = Path(original_command[0]).parents[4]
env = os.environ.copy()
env['LD_LIBRARY_PATH'] = str(tools / 'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH', '')
env['PATH'] = str(Path(original_command[0]).parent) + ':' + str(tools.parent / 'pwsh-7.4.6') + ':' + env.get('PATH', '')
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
before = sha(header)
cases = {
    'clean-first': r'''
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#if defined(NOMINMAX) || defined(min) || defined(max)
#error Storage header leaked Win32 configuration or min/max macros
#endif
#include "dlssnr/backend/LemmylevniControlsSettings.h"
static_assert(std::min(3, 8) == 3 && std::max(3, 8) == 8);
''',
    'caller-nominmax-zero': r'''
#define NOMINMAX 0
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#ifndef NOMINMAX
#error Caller NOMINMAX was removed
#endif
#if NOMINMAX != 0 || defined(min) || defined(max)
#error Caller NOMINMAX value changed or min/max leaked
#endif
#include "dlssnr/backend/LemmylevniControlsSettings.h"
static_assert(std::min(3, 8) == 3 && std::max(3, 8) == 8);
''',
    'windows-first': r'''
#include <windows.h>
#if !defined(min) || !defined(max) || defined(NOMINMAX)
#error Probe requires the real Windows default macro state
#endif
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#if !defined(min) || !defined(max) || defined(NOMINMAX)
#error Storage header changed the pre-existing Windows macro state
#endif
static_assert(min(3, 8) == 3 && max(3, 8) == 8);
static_assert((std::min)(3, 8) == 3 && (std::max)(3, 8) == 8);
''',
    'caller-custom-macros': r'''
#define NOMINMAX
#define min(a, b) ((a) + (b) + 17)
#define max(a, b) ((a) + (b) + 29)
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#if !defined(NOMINMAX) || !defined(min) || !defined(max)
#error Storage header removed caller macro definitions
#endif
#define STRINGIZE_INNER(value) #value
#define STRINGIZE(value) STRINGIZE_INNER(value)
static_assert(sizeof(STRINGIZE(NOMINMAX)) == 1);
static_assert(min(2, 3) == 22 && max(2, 3) == 34);
static_assert((std::min)(3, 8) == 3 && (std::max)(3, 8) == 8);
''',
}
rows = []
def compile_one(name, cmd, input_file, object_file):
    result = subprocess.run(cmd, cwd=repo / 'OptiScaler', env=env,
                            capture_output=True, text=True, errors='replace')
    log = out / (name + '.log')
    log.write_text(result.stdout + result.stderr)
    row = {'case': name, 'compile_exit': result.returncode, 'command': cmd,
           'cwd': str(repo / 'OptiScaler'), 'source_sha256': sha(input_file),
           'log': str(log), 'log_sha256': sha(log), 'object_exists': object_file.is_file()}
    if object_file.exists(): row['object_sha256'] = sha(object_file)
    rows.append(row)
    print(name, 'compile_exit=' + str(result.returncode), flush=True)
    if result.returncode: print((result.stdout + result.stderr)[-4000:], flush=True)

compile_one('actual-controls-tu', command, source, out / 'LemmylevniControls.obj')
for name, text in cases.items():
    unit = out / (name + '.cpp')
    unit.write_text(text)
    obj = out / (name + '.obj')
    cmd = command.copy()
    cmd[source_index] = str(unit)
    cmd[object_index] = '/Fo' + str(obj)
    compile_one(name, cmd, unit, obj)
assert sha(header) == before, 'Source changed during compilation'
source_names = ['OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h',
                'OptiScaler/dlssnr/backend/LemmylevniControls.cpp',
                'OptiScaler/dlssnr/backend/LemmylevniControls.h',
                'OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h',
                'third_party/mochizuki/windows/src/core/nr_fast.hpp']
sdk = tools / 'msvc/sdk/include'
report = {'passed': all(row['compile_exit'] == 0 for row in rows),
          'source_base_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip(),
          'cases': rows, 'source_hashes': {name: sha(repo / name) for name in source_names},
          'original_command': original_command, 'original_cwd': entry['cwd'],
          'command_adaptations': ['checkout path', 'case-overlay checkout paths', 'output object path'],
          'original_journal_sha256': sha(journal), 'original_overlay_sha256': sha(original_overlay),
          'overlay_sha256': sha(overlay), 'driver_sha256': sha(Path(__file__)),
          'compiler_sha256': sha(Path(original_command[0])),
          'windows_header_sha256': sha(sdk / 'um/windows.h'),
          'minwindef_sha256': sha(sdk / 'shared/minwindef.h'),
          'windows_target': 'x86_64-pc-windows-msvc', 'actual_windows_sdk': True,
          'windows_executed': False, 'gpu_executed': False,
          'scope': 'Compile-only actual production TU and four real Windows SDK header configurations; no global flags changed and no platform stubs.'}
(out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
raise SystemExit(0 if report['passed'] else 1)

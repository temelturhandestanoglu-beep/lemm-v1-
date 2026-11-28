#!/usr/bin/env python3
"""Replay real production Mochi menu widgets against production atomic settings code.

Before the inline panel exists, runs the existing DrawNativeSettings and fails
behaviorally because the user's requested controls are absent from the UI.
Windows file handles/publication and the external route notification are the
controlled boundaries; ImGui, Read/SaveNativeConfig, observer, and SaveEdit run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--case', action='append')
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    backend = root / 'OptiScaler/dlssnr/backend'
    official = backend / 'MochizukiOfficialControlsMenu.h'
    menu = official if official.exists() else backend / 'MochizukiNativeSettingsMenu.h'
    snapshot = out / 'production-menu.snapshot.h'
    def snapshot_text(header):
        def absolute_include(match):
            target = header.parent / match.group(1)
            if target.resolve() == official.resolve() and official.exists(): target = snapshot
            return '#include "' + str(target.resolve()) + '"' if target.is_file() else match.group(0)
        return re.sub(r'#include\s+"([^"]+)"', absolute_include, header.read_text())
    snapshot.write_text(snapshot_text(menu))
    wrapper = backend / 'MochizukiNativeSettingsMenu.h'
    wrapper_snapshot = out / 'production-wrapper.snapshot.h' if official.exists() else snapshot
    if official.exists(): wrapper_snapshot.write_text(snapshot_text(wrapper))
    host = backend / 'LemmylevniControls.cpp'
    routes = backend / 'MochizukiRouteController.cpp'
    host_functions = '\n'.join(function(host.read_text(), signature) for signature in
                               ('bool ReadNativeConfig(', 'bool SaveNativeConfig(', 'bool SelectNativeAdapter('))
    fixture = Path(__file__).with_suffix('.cpp.in')
    source = out / 'menu-replay.cpp'
    source.write_text(fixture.read_text().replace('@HOST_FUNCTIONS@', host_functions)
                      .replace('@OPEN_FUNCTION@', function(routes.read_text(), 'bool MochizukiOpenNativeControls('))
                      .replace('@MENU_HEADER@', str(snapshot))
                      .replace('@WRAPPER_HEADER@', str(wrapper_snapshot))
                      .replace('@DRAW@', 'DrawOfficialControls(native);' if official.exists() else 'DrawNativeSettings();')
                      .replace('@PENDING@', 'return OfficialControlsPending();' if official.exists() else 'return false;'))
    imgui = root / 'OptiScaler/include/imgui'
    config = out / 'imconfig-test.h'
    config.write_text('#include "' + str(imgui / 'imconfig.h') + '"\n'
                      '#undef IMGUI_ENABLE_FREETYPE\n#define IMGUI_ENABLE_TEST_ENGINE\n')
    exe = out / 'menu-replay'
    command = ['c++', '-std=c++20', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=undefined', '-fno-sanitize-recover=all', '-pthread',
               '-DIMGUI_USER_CONFIG="' + str(config) + '"',
               '-I' + str(root / 'tests/settings-win-stubs'), '-I' + str(backend),
               '-I' + str(root / 'OptiScaler/include'), '-I' + str(imgui),
               str(source), *(str(imgui / (name + '.cpp')) for name in
                              ('imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets')), '-o', str(exe)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    print('compile', build.returncode, flush=True)
    cases = args.case or ['visible-native', 'disabled-compatibility', 'memory-publication',
                          'history-precision', 'layer-frame-reuse', 'global-frame-reuse',
                          'missing-global-processing', 'wilsjo2-layer-frame-reuse',
                          'wilsjo2-global-frame-reuse', 'wilsjo2-global-auto-present', 'wilsjo2-global-missing-present',
                          'fast-hybrid', 'wilsjo2-fast-feedback',
                          'interleaved-conflict', 'interleaved-selection-conflict', 'clear-existing-reuse-conflict',
                          'publication-failure', 'concurrent-edit',
                          'materialize-renodx', 'materialize-wilsjo2', 'clone-layer-disabled',
                          'wilsjo2-named-feedback', 'small-balanced-display', 'inspect-layer-debug',
                          'wilsjo2-duplicate-auto-state', 'wilsjo2-layer-duplicate-auto-state',
                          'wilsjo2-duplicate-auto-materialization', 'wilsjo2-duplicate-empty-materialization',
                          'wilsjo2-duplicate-auto-placement',
                          'duplicate-layer-edit', 'duplicate-global-materialization',
                          'wrapper-typed-draft', 'wrapper-raw-draft', 'wrapper-blocked-compatibility',
                          'open-keeps-adapter', 'native-open-keeps-settings']
    results = []
    if build.returncode:
        print(build.stderr, flush=True)
    else:
        for case in cases:
            run = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=20)
            (out / (case + '.log')).write_text(run.stdout + run.stderr)
            print(case, run.returncode, run.stdout, run.stderr, flush=True)
            results.append({'case': case, 'exit_code': run.returncode})
    inputs = [host, routes, menu, backend / 'mochizuki_runtime/MochizukiSettingsTransaction.h',
              backend / 'mochizuki_runtime/MochizukiSettingsMigration.h', fixture, Path(__file__), source, config, snapshot,
              wrapper, wrapper_snapshot]
    (out / 'results.json').write_text(json.dumps({
        'compile_exit_code': build.returncode, 'compile_command': command,
        'cases': results, 'production_menu': str(menu),
        'input_sha256': {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
        'scope': 'Actual ImGui widget mouse clicks; actual production menu and native settings transaction '
                 'using controlled Win32 file/publication boundary and route notification. '
                 'No native menu rendering hook, Windows process, shader, GPU or game execution.',
        'gpu_executed': False, 'windows_executed': False,
    }, indent=2) + '\n')
    return int(bool(build.returncode) or any(row['exit_code'] for row in results))

if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""MFG kanıt ayrımı ve Türkçe panel için CPU kontrolleri; gerçek GPU testi değildir."""
import argparse
import json
from pathlib import Path
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
repo, out = a.repo.resolve(), a.out.resolve()
out.mkdir(parents=True, exist_ok=True)
records = []

def run(name, command):
    command = [str(item) for item in command]
    result = subprocess.run(command, cwd=repo, capture_output=True, text=True)
    (out / (name + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
    records.append({'name': name, 'command': command, 'exit_code': result.returncode})
    (out / 'results.json').write_text(json.dumps({
        'commands': records, 'gpu_executed': False, 'windows_executed': False,
        'imgui_test_rasterizer': 'stb; production uses FreeType',
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(name, result.returncode, flush=True)
    if result.returncode:
        raise SystemExit(result.stdout + result.stderr)

for variant, flags in [('ubsan', ['-O1', '-g', '-fsanitize=undefined']), ('fast', ['-O2', '-ffast-math'])]:
    exe = out / ('mfg_telemetry_' + variant)
    run(variant + '-compile', ['c++', '-std=c++20', '-pthread', *flags,
        repo / 'tests/mfg_telemetry.cpp', '-o', exe])
    run(variant + '-run', [exe])
    model_exe = out / ('model_comparison_' + variant)
    run('model-' + variant + '-compile', ['c++', '-std=c++20', '-pthread', *flags,
        repo / 'tests/model_comparison.cpp', '-o', model_exe])
    for locale_name, suffix in [('C', 'c'), ('tr_TR.utf8', 'tr')]:
        name = 'model-' + variant + '-run-' + suffix
        run(name, [model_exe, locale_name])
        captured = json.loads((out / (name + '.log')).read_text().splitlines()[0])
        assert captured['statistics_valid'] and captured['sample_count'] == 120
        assert not captured['model_identity_verified'] and len(captured['samples_ms']) == 120
        assert captured['mean_ms'] == 60.5 and captured['median_ms'] == 60.5

for script, name in [('test_child_mfg_evidence.py', 'child'), ('test_mochi_presented_telemetry.py', 'mochi')]:
    run(name, ['python3', repo / 'tests' / script, '--out', out / name])

imgui = repo / 'OptiScaler/include/imgui'
config = out / 'imconfig-test.h'
config.write_text('#include "' + str(imgui / 'imconfig.h') + '"\n#undef IMGUI_ENABLE_FREETYPE\n', encoding='utf-8')
flags = ['c++', '-std=c++20', '-pthread', '-O1', '-g', '-fsanitize=undefined',
         '-DIMGUI_USER_CONFIG="' + str(config) + '"',
         '-I' + str(repo / 'OptiScaler'), '-I' + str(repo / 'OptiScaler/include')]
objects = []
for unit in ['imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets']:
    obj = out / (unit + '.o')
    run(unit, [*flags, '-c', imgui / (unit + '.cpp'), '-o', obj])
    objects.append(obj)
exe = out / 'mfg_telemetry_ui'
run('ui-compile', [*flags, repo / 'tests/mfg_telemetry_ui.cpp', *objects, '-o', exe])
run('ui-run', [exe])
model_ui = out / 'model_status_ui'
run('model-ui-compile', [*flags, repo / 'tests/model_status_ui.cpp', *objects, '-o', model_ui])
run('model-ui-run', [model_ui])
observer_ui = out / 'presentation_observer_ui'
run('observer-ui-compile', [*flags, repo / 'tests/presentation_observer_ui.cpp', *objects, '-o', observer_ui])
run('observer-ui-run', [observer_ui])
guide_ui = out / 'legacy_guide_ui'
run('guide-ui-compile', [*flags, repo / 'tests/legacy_guide_ui.cpp', *objects, '-o', guide_ui])
run('guide-ui-run', [guide_ui])
binding = out / 'observer_binding'
run('observer-binding-compile', ['c++','-std=c++20','-pthread','-O1','-g','-fsanitize=undefined',
    repo / 'tests/observer_binding.cpp','-o',binding])
run('observer-binding-run',[binding])
controller = out / 'presentation_controller'
run('observer-controller-compile', ['c++','-std=c++20','-pthread','-O1','-g','-fsanitize=undefined',
    '-Wall','-Wextra','-Werror','-I'+str(repo/'OptiScaler'),'-I'+str(repo/'OptiScaler/include'),
    repo/'tests/presentation_controller.cpp','-o',controller])
run('observer-controller-run',[controller])
print('Başarılı: CPU sözleşmeleri ve ImGui çizim listesi; Windows, GPU veya oyun çalıştırılmadı.')

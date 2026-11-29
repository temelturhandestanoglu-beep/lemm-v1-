"""Hold a real compatibility slider through writes and worker refreshes."""
import argparse
import json
from pathlib import Path
import subprocess
from test_daniel_bootstrap import cpp_block

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'OptiScaler/dlssnr/backend'

def compose():
    controls = (BACKEND / 'LemmylevniControls.cpp').read_text()
    menu = (ROOT / 'OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text()
    widgets = (BACKEND / 'LemmylevniControlsMenu.h').read_text()
    unit = (ROOT / 'tests/mochizuki_model_alias20.cpp.in').read_text().split('namespace lemmy::detail {')[0]
    empty_backend, = (line for line in unit.splitlines() if line.startswith('namespace DlssNr::Backend {'))
    unit = unit.replace(empty_backend, '')
    route = (BACKEND / 'MochizukiRouteController.cpp').read_text()
    notifications = '\n'.join(cpp_block(route, marker) for marker in
        ('void Invalidate()', 'void MochizukiSelectionChanged()', 'void MochizukiSettingsChanged()',
         'void MochizukiLiveSettingsChanged()', 'std::uint64_t MochizukiSettingsGeneration()'))
    loop=cpp_block(route,'DWORD WINAPI Run(')
    watcher=loop[loop.index('            std::error_code error;'):loop.index('            const auto revision=')]
    notifications += '\n' + cpp_block((BACKEND / 'Selector.cpp').read_text(),'void ModelChanged(')
    advanced='        LemmylevniControls::MenuWriteRevision::Advanced(value);'
    assert notifications.count(advanced)==1
    notifications=notifications.replace(advanced,'        Split(holdAfterCas);\n'+advanced)
    read = 'return FileOps(path).Read(text,missing);'
    assert unit.count(read) == 1
    unit = unit.replace('namespace lemmy::store {', '#include <functional>\n#include <semaphore>\n'
        'inline std::binary_semaphore entered{0},resume{0};\ninline std::atomic<bool> park{false};\n'
        'inline thread_local bool workerRole=false;\nnamespace lemmy::store {', 1)
    unit = unit.replace(read, 'const bool ok=FileOps(path).Read(text,missing);\n'
        '    if(workerRole && park.exchange(false)){entered.release();resume.acquire();}\n    return ok;')
    unit = unit.replace('enum class SaveFault', 'inline void (*onLock)()=nullptr;\nenum class SaveFault')
    unit = unit.replace('bool Lock() override {return fault!=SaveFault::Lock;}',
                        'bool Lock() override {if(onLock)onLock();return fault!=SaveFault::Lock;}')
    unit = unit.replace('inline void (*onLock)()=nullptr;', 'inline std::function<void()> afterPublish;\ninline unsigned successfulPublishes=0;\ninline void (*onLock)()=nullptr;')
    unit = unit.replace('return bool(file<<staged);', 'bool ok=bool(file<<staged);file.close();if(ok){++successfulPublishes;if(afterPublish)afterPublish();}return ok;')
    platform = (ROOT / 'tests/nr_menu_interaction_hf6.cpp.in').read_text()
    controls_start = controls.index('namespace DlssNr::LemmylevniControls {')
    controls_end = controls.index('namespace {\nstd::string MigrationHostSettings')
    cache_start = controls.index('namespace {\nusing MenuClock')
    production = controls[controls_start:controls_end] + cpp_block(controls,"bool ReadNativeConfig(") + controls[cache_start:]
    sampled='    const auto generation=Backend::MochizukiSettingsGeneration();'
    assert production[production.index('std::shared_ptr<const MenuSettings> ObserveMenuSettings()'):].count(sampled)>=1
    production=production.replace(sampled,sampled+'\n    Backend::Split(Backend::holdAfterRead);',1)
    tooltip = (ROOT / 'OptiScaler/menu/LemmylevniHelp.h').read_text().split('inline void HelpMarker(')[0]
    tooltip = tooltip.removeprefix('#pragma once\n').replace('ImGui::TextUnformatted(text);', 'ImGui::TextUnformatted(text); drawnTooltip=text;') + '}\n'
    start = widgets.index('inline bool DrawNetwork(')
    widget_code = widgets[start:widgets.index('// Lemmylevni 1.4.9:', start)]
    fast=cpp_block(widget_code,'inline bool DrawFastPasses(')
    widget_code=widget_code.replace(fast,fast.replace('return changed;', '::drawnStrength=options.fast.edit_strength; return changed;'))
    def line(fragment):
        match, = (line.strip() for line in menu.splitlines() if fragment in line)
        return match
    guard = line('static thread_local LemmylevniControls::CompatibilityDrag')+'\n'+line('if(!compatibilityDrag.Prepare(')
    view = line('auto menuSettings=')
    assert menu.index(view)<menu.index(line('if(!compatibilityDrag.Prepare('))<menu.index(line('auto lemmy = '))
    assert 'ObserveMenuSettings()' in view
    save = line('if (!LemmylevniControls::WriteChanges(')
    return (unit + platform.replace('@NOTIFICATIONS@', notifications).replace('@CONTROLS@', production).replace('@TOOLTIP@', tooltip).replace('@WATCH@',watcher)
            .replace('@WIDGETS@', widget_code).replace('@VIEW@', view).replace('@GUARD@', guard)
            .replace('@OWNER@',line('const bool officialControlsOwn=')).replace('@OPTIONS@', line('auto lemmy = ')).replace('@MODEL@', line(' oldInstalled = '))
            .replace('@NETWORK@', line('const bool networkSelected = ')).replace('@SAVE@', save)
            .replace('@DRAW@', line('compatibilityDrag.Draw(LemmylevniControls::DrawFastPasses,lemmy)')))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--watcher-only',action='store_true')
    parser.add_argument('--linear-only',action='store_true')
    args=parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    unit = out / 'interaction.cpp'
    unit.write_text(compose())
    imgui = ROOT / 'OptiScaler/include/imgui'
    config = out / 'imgui-config.h'
    config.write_text('#include "' + str(imgui / 'imconfig.h') + '"\n#undef IMGUI_ENABLE_FREETYPE\n')
    cases = ('watch-view-split','watch-cas-split','watch-cas-multi','watch-cas-release','watch-cas-expired','watch-cas-foreign','watch-cas-document','watch-cas-epoch','watch-short','watch-long','watch-before-notify','watch-coalesced','watch-replay','watch-gap','watch-stale-epoch','watch-wrong-old','watch-external','watch-route','short','long','delayed','stale-live','expiry','failed','generation','external','overlap',
             'foreign-notification','stale-generation','status','invalid','missing','read-error','tooltip-unknown','tooltip-absent','tooltip-present')
    if args.watcher_only:cases=tuple(name for name in cases if name.startswith('watch-'))
    if args.linear_only:cases=('watch-short','watch-view-split','watch-cas-split','watch-cas-multi','watch-cas-release','watch-cas-expired','watch-cas-foreign','watch-cas-document','watch-cas-epoch','watch-gap','watch-route','watch-stale-epoch','watch-replay','expiry','failed','overlap')
    exe = out / 'interaction'
    cmd = ['c++','-std=c++20','-O0','-pthread','-DIMGUI_ENABLE_TEST_ENGINE',
           '-DIMGUI_USER_CONFIG="' + str(config) + '"','-I' + str(ROOT),'-I' + str(imgui),
           '-I' + str(imgui.parent),'-I' + str(ROOT / 'external/nlohmann'),str(unit),
           *(str(imgui / (name + '.cpp')) for name in ('imgui','imgui_draw','imgui_tables','imgui_widgets')),
           '-o',str(exe)]
    build = subprocess.run(cmd,capture_output=True,text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    results = {}
    if build.returncode:
        print(build.stderr)
    else:
        for name in cases:
            folder = out / name
            r = subprocess.run([str(exe),name,str(folder)],capture_output=True,text=True,timeout=12)
            (out / (name + '.log')).write_text(r.stdout + r.stderr)
            ini = folder / 'dlssnr-amd.ini'
            if ini.is_file():
                (out / (name + '-settings.txt')).write_bytes(ini.read_bytes())
            results[name] = r.returncode
            print(name,r.returncode,(r.stdout + r.stderr).strip().split('\n')[-1],flush=True)
    passed = build.returncode == 0 and all(x == 0 for x in results.values())
    (out / 'results.json').write_text(json.dumps(dict(compile=build.returncode,command=cmd,cases=results,passed=passed),indent=2)+'\n')
    return int(not passed)

if __name__ == '__main__':
    raise SystemExit(main())


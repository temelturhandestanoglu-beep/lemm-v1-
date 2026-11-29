#!/usr/bin/env python3
"""Actual model host/profile preflight and manifest-pin behavior; filesystem fixtures, no Windows/GPU run."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]

def function(text, marker):
    start=text.index(marker);end=text.index('{',start)+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    controls=ROOT/'OptiScaler/dlssnr/backend/LemmylevniControls.cpp'
    menu=ROOT/'OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h'
    settings=ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/lemmy_settings.hpp'
    backend=controls.with_name('LmxxfBackend.cpp')
    runtime=settings.with_name('MochizukiNrRuntime.cpp')
    fixture=ROOT/'tests/mochizuki_model_alias20.cpp.in'
    menu_fixture=ROOT/'tests/optimized_alias_menu_flags.cpp.in'
    render=ROOT/'OptiScaler/dlssnr/DlssNr_Menu.cpp'
    menu_source=render.read_text()
    start=menu_source.index('ImGui::SeparatorText("Network");')
    network_end='lemmyChanged |= networkSelected;'
    end=menu_source.index(network_end,start)+len(network_end)
    menu_test=menu_fixture.read_text().replace('@MENU_DRAW@',menu_source[start:end])
    menu_test=menu_test.replace('@MENU_SAVE@',function(menu_source,'if (lemmyChanged)'))
    profile_fixture=ROOT/'tests/optimized_alias_profile.cpp.in'
    code=fixture.read_text().replace('@MENU_TEST@',menu_test).replace('@PROFILE_TEST@',profile_fixture.read_text())
    from nr_asset_config_fixture import methods
    code=code.replace('@PENDING_ACCESSOR@',methods())
    for marker,source,prefix in [('PROFILE_PREPARE',menu,'    bool Prepare(const Document&'),
                                 ('SETTINGS_READ',settings,'    Settings Read() const'),
                                 ('UTF8_NAME',menu,'inline std::string Utf8Name('),
                                 ('OPTION_TEXT',menu,'template<class Option> std::string OptionText'),
                                 ('APPLY_OPTION',menu,'template<class Option> void ApplyOption'),
                                 ('PROFILE_CAPTURE',menu,'    Document Capture()'),
                                 ('PROFILE_PERSIST',menu,'    bool PersistNetwork('),
                                 ('PROFILE_COMMIT',menu,'    void Commit('),
                                 ('HOST_FRAME',backend,'MochizukiFrameSettings MochizukiFrame(')]:
        code=code.replace('@'+marker+'@',function(source.read_text(),prefix))
    # Compile only the actual compatibility-control functions used here. Native migration
    # has its own Config/owner fixture; copying that unrelated namespace would fake it.
    controls_source=controls.read_text()
    compatibility=function(controls_source,'namespace DlssNr::LemmylevniControls').split('\nnamespace {\nstd::string MigrationHostSettings',1)[0]
    compatibility+='\n'+function(controls_source,'bool OriginalModelInstalled()')
    compatibility+='\n}\n'
    code=code.replace('@CONTROLS_IMPLEMENTATION@',compatibility)
    profile_source=menu.read_text()
    type_marker='struct ResultPresetAdapter'
    comparison_type=(function(profile_source,type_marker)+';') if type_marker in profile_source else ''
    comparison_draw=function(profile_source,'inline void DrawResultPreset(')
    adapter_decl,= (line.strip() for line in comparison_draw.splitlines() if ' adapter{' in line)
    observation=comparison_draw.split(adapter_decl,1)[1].split('const bool returning=',1)[0]
    code=code.replace('@COMPARISON_OBSERVE@',observation)
    code=code.replace('@RESULT_ADAPTER@',comparison_type).replace('@COMPARISON_SETUP@',adapter_decl)
    # Compile the host's actual official-network decisions without a Vulkan session.
    source=runtime.read_text()
    start=source.index('            bool historyF16 = lemmySet.historyF16')
    end=source.index('            nr::renodx::Settings reno;',start)
    code=code.replace('@CONTROL_INITIALIZERS@',source[start:end])
    start=source.index('                std::lock_guard lock(s->controlsMutex);',start)
    code=code.replace('@CONTROL_LOCK@',source[start:source.index(';',start)+1])
    start=source.index('                styleGrade = s->controls.styleGrade;',start)+len('                styleGrade = s->controls.styleGrade;')
    end=source.index('                model.history_strength = history;',start)
    code=code.replace('@CONTROL_NETWORK_SNAPSHOT@',source[start:end])
    publish=function(source,'int32_t SetControls(')
    start=publish.index('        std::lock_guard lock(s->controlsMutex);')
    end=publish.index('        s->modelTelemetry.SettingsChanged();',start)
    code=code.replace('@CONTROL_PUBLISH@',publish[start:end])
    for marker,prefix in [('FRAME_ORIGINAL','const bool original = (!lemmySet.'),
                          ('NETWORK','config.network ='),('LAYERS','config.layers =')]:
        start=source.index(prefix)
        code=code.replace('@'+marker+'@',source[start:source.index(';',start)+1])
    # Preserve production ABI canonicalization and precedence over dormant host flags.
    start=source.index('// The semantic ABI is independent')
    end=source.index('// The RenoDX stage:',start)
    code=code.replace('@SEMANTIC_SELECTION@',source[start:end])
    unit=out/'host.cpp';unit.write_text(code);rows=[]
    imgui=ROOT/'OptiScaler/include/imgui'
    imconfig=out/'imgui-test-config.h'
    imconfig.write_text(f'#include "{imgui / "imconfig.h"}"\n#undef IMGUI_ENABLE_FREETYPE\n')
    imgui_flags=['-DIMGUI_USER_CONFIG="'+str(imconfig)+'"', '-I'+str(ROOT/'OptiScaler/include'), '-I'+str(imgui)]
    imgui_sources=[imgui/(stem+'.cpp') for stem in ('imgui','imgui_draw','imgui_tables','imgui_widgets')]
    imgui_cmd=['g++','-std=c++20',*imgui_flags,'-c',*map(str,imgui_sources)]
    built=subprocess.run(imgui_cmd,cwd=out,capture_output=True,text=True)
    (out/'imgui-compile.log').write_text(built.stdout+built.stderr)
    if built.returncode:
        print(built.stderr)
        return built.returncode
    for name,source in [('host',unit),('assets',ROOT/'tests/nr_engine_assets.cpp')]:
        exe=out/name
        cmd=['g++','-std=c++20','-pthread','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
             '-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT),
             '-I'+str(ROOT/'external/nlohmann'),str(source),'-o',str(exe)]
        if name=='host':
            cmd[1:1]=imgui_flags
            cmd.extend(str(out/(p.stem+'.o')) for p in imgui_sources)
        compiled=subprocess.run(cmd,capture_output=True,text=True)
        (out/(name+'-compile.log')).write_text(compiled.stdout+compiled.stderr)
        run=subprocess.run([str(exe),str(out/'host-files')],capture_output=True,text=True) if compiled.returncode==0 else None
        text=run.stdout+run.stderr if run else compiled.stdout+compiled.stderr
        (out/(name+'-run.log')).write_text(text)
        rows.append(dict(name=name,compile_command=cmd,compile_exit=compiled.returncode,run_exit=run.returncode if run else None))
        print(name+':\n'+text,end='')
    sources=[controls,menu,settings,backend,runtime,fixture,menu_fixture,profile_fixture,*imgui_sources,imgui/"imconfig.h",Path(__file__),ROOT/'tests/nr_engine_assets.cpp',ROOT/'OptiScaler/Config.h',
             ROOT/'OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h',
             ROOT/'OptiScaler/dlssnr/backend/MochizukiResultPreset.h',
             ROOT/'OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h',ROOT/'OptiScaler/dlssnr/backend/LemmylevniControls.h',
             controls.with_name('ObservedNrOptions.h'),
             ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h',
             ROOT/'OptiScaler/dlssnr/backend/LemmylevniControlsMenu.h',ROOT/'OptiScaler/dlssnr/backend/LemmylevniPageSettings.h',
             ROOT/'OptiScaler/dlssnr/backend/LemmylevniModelChoice.h',
             ROOT/'OptiScaler/dlssnr/backend/lmxxf_runtime/LmxxfNrApi.h',
             ROOT/'OptiScaler/dlssnr/backend/NrEngineAssets.h',ROOT/'OptiScaler/dlssnr/backend/NrAssetModelSelection.h',
             ROOT/'OptiScaler/dlssnr/DlssNr_Menu.cpp',ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h',
             ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsStore.h',
             ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsWin.h',
             ROOT/'third_party/mochizuki/windows/src/core/nr_model_paths.hpp',
             ROOT/'packaging/v20/tests/fixtures/opennr/OptiScaler.ini',ROOT/'packaging/v20/tests/fixtures/opennr/dlssnr-amd.ini']
    report=dict(passed=all(r['run_exit']==0 for r in rows),results=rows,
                imgui_compile_command=imgui_cmd,imgui_compile_exit=built.returncode,
                sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                scope='Actual host model availability, settings Read/WriteChanges, frame flags and caller network mapping, real CPU ImGui Network clicks + extracted RenderMenu draw/save blocks, comparison apply/restore, named profile capture/save/parse/apply/undo and failure ordering, VerifyMochi and its model selection watch; Win32 attributes and settings-store I/O mapped to controlled files, device RDNA3 metadata supplied, LUT GPU preparation substituted, explicit hash-verifier fixture (no model weights).',
                windows_executed=False,gpu_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())

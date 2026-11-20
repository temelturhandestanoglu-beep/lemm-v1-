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
    fixture=ROOT/'tests/mochizuki_model_alias20.cpp.in'
    code=fixture.read_text()
    for marker,source,prefix in [('ORIGINAL_INSTALLED',controls,'bool OriginalModelInstalled('),
                                 ('INT4_INSTALLED',controls,'bool Int4ModelInstalled('),
                                 ('PROFILE_PREPARE',menu,'    bool Prepare(const Document&'),
                                 ('SETTINGS_READ',settings,'    Settings Read() const')]:
        code=code.replace('@'+marker+'@',function(source.read_text(),prefix))
    unit=out/'host.cpp';unit.write_text(code);rows=[]
    for name,source in [('host',unit),('assets',ROOT/'tests/nr_engine_assets.cpp')]:
        exe=out/name
        cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
             '-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT),
             '-I'+str(ROOT/'external/nlohmann'),str(source),'-o',str(exe)]
        compiled=subprocess.run(cmd,capture_output=True,text=True)
        (out/(name+'-compile.log')).write_text(compiled.stdout+compiled.stderr)
        run=subprocess.run([str(exe),str(out/'host-files')],capture_output=True,text=True) if compiled.returncode==0 else None
        text=run.stdout+run.stderr if run else compiled.stdout+compiled.stderr
        (out/(name+'-run.log')).write_text(text)
        rows.append(dict(name=name,compile_command=cmd,compile_exit=compiled.returncode,run_exit=run.returncode if run else None))
        print(name+':\n'+text,end='')
    sources=[controls,menu,settings,fixture,Path(__file__),ROOT/'tests/nr_engine_assets.cpp',
             ROOT/'OptiScaler/dlssnr/backend/NrEngineAssets.h',ROOT/'OptiScaler/dlssnr/backend/NrAssetModelSelection.h',
             ROOT/'OptiScaler/dlssnr/DlssNr_Menu.cpp',ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h',
             ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsStore.h',
             ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsWin.h',
             ROOT/'third_party/mochizuki/windows/src/core/nr_model_paths.hpp',
             ROOT/'packaging/v20/tests/fixtures/opennr/OptiScaler.ini',ROOT/'packaging/v20/tests/fixtures/opennr/dlssnr-amd.ini']
    report=dict(passed=all(r['run_exit']==0 for r in rows),results=rows,
                sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                scope='Actual host model availability, settings Read, profile Prepare, VerifyMochi and its model selection watch; Win32 file attributes mapped to controlled filesystem, LUT GPU preparation substituted, explicit hash-verifier fixture (no model weights).',
                windows_executed=False,gpu_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())

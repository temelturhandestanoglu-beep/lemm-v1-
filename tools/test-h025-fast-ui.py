#!/usr/bin/env python3
"""Bounded CPU/ImGui tests for H025 Fast status, Turkish fonts and display IDs."""
import argparse
import json
from pathlib import Path
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
imgui=repo/'OptiScaler/include/imgui';config=out/'imconfig-test.h'
config.write_text('#include "'+str(imgui/'imconfig.h')+'"\n#undef IMGUI_ENABLE_FREETYPE\n')
records=[]
def run(name,command):
    result=subprocess.run([str(x) for x in command],cwd=repo,capture_output=True,text=True)
    (out/(name+'.log')).write_text(result.stdout+result.stderr)
    records.append({'name':name,'command':[str(x) for x in command],'exit_code':result.returncode})
    print(name,result.returncode,flush=True)
    (out/'results.json').write_text(json.dumps({'commands':records,'gpu_executed':False},indent=2)+'\n')
    if result.returncode:raise SystemExit(result.stdout+result.stderr)
flags=['g++','-std=c++20','-pthread','-O1','-Wall','-Wextra','-Werror','-DIMGUI_USER_CONFIG="'+str(config)+'"','-I'+str(repo/'OptiScaler/include')]
objects=[]
for unit in ['imgui','imgui_draw','imgui_tables','imgui_widgets']:
    obj=out/(unit+'.o');objects.append(obj);run(unit,flags+['-c',imgui/(unit+'.cpp'),'-o',obj])
for name in ['lemmylevni_fast_controls','lemmylevni_turkish_ui','mochizuki_fast_frame_plan','mochizuki_fast_telemetry']:
    extra=objects if name.startswith('lemmylevni_') else []
    run(name+'-compile',flags+[repo/'tests'/(name+'.cpp'),*extra,'-o',out/name])
    run(name,[out/name])
print('PASS CPU/ImGui only; no Windows, GPU or game execution')

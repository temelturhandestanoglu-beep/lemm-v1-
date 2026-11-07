#!/usr/bin/env python3
"""Türkçe kapsam, bağımsız profil ve gerçek ImGui CPU çizim sözleşmeleri."""
import argparse
import json
from pathlib import Path
import subprocess
from concurrent.futures import ThreadPoolExecutor

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--cxx',default='c++')
a=p.parse_args();repo=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
records=[]

def run(name,command):
    command=list(map(str,command));result=subprocess.run(command,cwd=repo,capture_output=True,text=True)
    (out/(name+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
    record={'name':name,'command':command,'exit_code':result.returncode};records.append(record)
    print(name,result.returncode,flush=True)
    return record

def require(record):
    if record['exit_code']:
        save();raise SystemExit((out/(record['name']+'.log')).read_text())

def save():
    (out/'results.json').write_text(json.dumps({'commands':records,'gpu_executed':False,'windows_executed':False,
        'imgui_rasterizer':'stb; üretim FreeType kullanır','scope':'CPU çizim listesi, glif ve sözleşme doğrulaması; gerçek oyun ekranı veya GPU testi değildir.'},ensure_ascii=False,indent=2)+'\n')

require(run('catalogue',['python3','tools/generate-turkish-catalogue.py','--check']))
require(run('coverage',['python3','tools/check-turkish-coverage.py','--output',out/'coverage.json']))
require(run('python-contracts',['python3','tests/test_turkish_localization.py']))
flags=[a.cxx,'-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I'+str(repo/'OptiScaler')]
for name in ['turkish_dynamic_status','legacy_mode_policy','xefg_overlay_text','nr_backend_selector']:
    exe=out/name;require(run(name+'-compile',flags+[repo/'tests'/(name+'.cpp'),'-o',exe]));require(run(name+'-run',[exe]))

imgui=repo/'OptiScaler/include/imgui';config=out/'imconfig-test.h'
config.write_text('#include "'+str(imgui/'imconfig.h')+'"\n#undef IMGUI_ENABLE_FREETYPE\n')
flags+=['-DIMGUI_USER_CONFIG="'+str(config)+'"','-I'+str(repo/'OptiScaler/include')]
objects=[];jobs=[]
for name in ['imgui','imgui_draw','imgui_tables','imgui_widgets']:
    obj=out/(name+'.o');objects.append(obj);jobs.append((name,flags+['-c',imgui/(name+'.cpp'),'-o',obj]))
with ThreadPoolExecutor(max_workers=2) as pool:
    for record in pool.map(lambda task:run(*task),jobs):require(record)
for name in ['lemmylevni_turkish_ui','nr_engine_menu']:
    exe=out/name;require(run(name+'-compile',flags+[repo/'tests'/(name+'.cpp'),*objects,'-o',exe]));require(run(name+'-run',[exe]))
save()
print('Başarılı: Türkçe kaynak kapsamı, biçim güvenliği, glifler, sabit kimlikler ve CPU menü çizimi.')

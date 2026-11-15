#!/usr/bin/env python3
"""Gömülü ve dışa aktarılan gerçek Film LUT'un üretim CPU yolu; GPU/oyun testi değildir."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();out=args.out.resolve()
if out.exists() and any(out.iterdir()): parser.error('Yeni veya boş kanıt klasörü gerekli.')
out.mkdir(parents=True,exist_ok=True)
records=[]
def run(name,command):
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
    (out/(name+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
    records.append({'name':name,'command':command,'exit_code':result.returncode})
    print(name,result.returncode,flush=True)
    return result.returncode==0

cube=ROOT/'packaging/v11/overlay/LUT-Ornekleri/Lemmylevni_Film_33.cube'
for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
    target=out/('film-lut-'+mode)
    if run(mode+'-compile',['c++','-std=c++20','-Wall','-Wextra','-Werror',*flags,'-I'+str(ROOT/'OptiScaler'),str(ROOT/'tests/film_lut.cpp'),'-o',str(target)]):
        run(mode+'-run',[str(target),str(cube)])
generator=ROOT/'tools/generate-film-lut.py'
if generator.exists():run('generated-data-check',[sys.executable,str(generator),'--check'])
paths=['tests/film_lut.cpp','tests/test_film_lut.py','tools/generate-film-lut.py','OptiScaler/dlssnr/LemmyLut.h','OptiScaler/dlssnr/LemmyFilmLutData.h',str(cube.relative_to(ROOT))]
report={'commands':records,'source_sha256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths if (ROOT/p).is_file()},
        'scope':'Gerçek üretim LUT ayrıştırma ve örnekleme kodu CPU üzerinde çalıştırıldı. Windows, GPU ve oyun görüntü kalitesi testi değildir.',
        'windows_executed':False,'gpu_executed':False}
(out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
sys.exit(int(any(r['exit_code'] for r in records)))

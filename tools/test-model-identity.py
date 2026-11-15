#!/usr/bin/env python3
"""Aktif model kimliği, ABI, örnek eşleştirme ve VRAM yayınını CPU'da sınar."""
import argparse
import json
from pathlib import Path
import subprocess

p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);rows=[]
for variant,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
    for name in ('model_identity','model_capture_identity','model_file_pin','mochizuki_model_status'):
        exe=out/(name+'-'+variant)
        cmd=['g++','-std=c++20','-Wall','-Wextra','-Werror','-pthread',*flags,str(root/'tests'/f'{name}.cpp'),'-o',str(exe)]
        built=subprocess.run(cmd,cwd=root,capture_output=True,text=True)
        (out/(exe.name+'-compile.log')).write_text(built.stdout+built.stderr)
        row={'name':name,'variant':variant,'command':cmd,'compile_exit':built.returncode}
        if not built.returncode:
            run=subprocess.run([str(exe)]+([str(out/'Türkçe-[model]')] if name=='model_file_pin' else []),cwd=root,capture_output=True,text=True)
            (out/(exe.name+'-run.log')).write_text(run.stdout+run.stderr);row['run_exit']=run.returncode
            if name=='model_capture_identity' and not run.returncode:
                document=json.loads(run.stdout)
                assert document['schema']=='Lemmylevni.NrGpuCapture.2' and document['model_identity_verified']
                assert document['sample_count']==120 and document['frame_width']==1920
        rows.append(row);print(name,variant,row.get('run_exit','derlenemedi'),flush=True)
report={'passed':all(x.get('run_exit')==0 for x in rows),'windows_executed':False,'gpu_executed':False,
        'scope':'Taşınabilir üretim hesapları; Windows dosya paylaşım kilidi ve GPU ölçümü çalıştırılmadı.','results':rows}
(out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
raise SystemExit(0 if report['passed'] else 1)

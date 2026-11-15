#!/usr/bin/env python3
"""Production bounded game-session and verdict tests. CPU fixtures, no real game/GPU."""
import argparse, hashlib, json, subprocess, zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[1];binary=a.out/'game-test';results=[]
menu=(root/'OptiScaler/menu/DiagnosticReportMenu.h').read_text();menu=menu[menu.index('namespace Lemmylevni::UI'):];fixture=(root/'tests/game_test_menu.cpp.in').read_text().replace('@MENU@',menu);menu_cpp=a.out/'menu.cpp';menu_cpp.write_text(fixture)
commands=[('compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I'+str(root/'OptiScaler'),str(root/'tests/game_test_report.cpp'),'-o',str(binary)]),('run',[str(binary),str(a.out/'game-test.zip')]),('menu_compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I'+str(root/'OptiScaler'),str(menu_cpp),'-o',str(a.out/'game-test-menu')]),('menu_run',[str(a.out/'game-test-menu')])]
review_binary=a.out/'review-boundaries'
commands.append(('review_compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I'+str(root/'OptiScaler'),str(root/'tests/game_test_review_boundaries.cpp'),'-o',str(review_binary)]))
commands.extend(('review_'+case,[str(review_binary),case]) for case in ('i1-zero','i1-single','i1-reset','i2-old','i2-clocks','i3-multiplier','i3-dynamic','i3-unknown','i3-zero-acceptance','m1-finish','m1-epoch','m1-full'))
for name,cmd in commands:
 r=subprocess.run(cmd,capture_output=True,text=True);log=r.stdout+r.stderr;(a.out/(name+'.log')).write_text(log);print(name,r.returncode,log[-5000:]);results.append(dict(name=name,exit_code=r.returncode,command=cmd))
 if r.returncode:break
if all(x['exit_code']==0 for x in results):
 try:
  with zipfile.ZipFile(a.out/'game-test.zip') as z:
   assert z.testzip() is None
   text=z.read('SONUC.txt').decode('utf8');report=json.loads(z.read('Rapor.json'))
   assert report['oyun_testi']['toplamlar']['kaydedilen_kare']==601
   assert report['fps_dusus_kaydi']['son_kareler'].__len__()==512
   assert 'Bu test aralığında izlenen hata belirtileri görülmedi' in text
   assert '[KULLANICI]' in text and '[DOSYA YOLU]' in text, 'SONUC redaction is applied before hashing'
   sums=dict(line.split('  ',1)[::-1] for line in z.read('SHA256SUMS.txt').decode().splitlines())
   assert set(sums)==set(z.namelist())-{'SHA256SUMS.txt'}
   for name in z.namelist():
    assert 'Mustafa' not in z.read(name).decode('utf8')
    if name in sums:assert hashlib.sha256(z.read(name)).hexdigest()==sums[name]
   assert all(i.flag_bits&0x800 for i in z.infolist())
  results.append(dict(name='independent_zip_reader',exit_code=0))
 except Exception as e:results.append(dict(name='independent_zip_reader',exit_code=1,error=str(e)))
sources=[root/'OptiScaler/telemetry/FrameDropTrace.h',root/'OptiScaler/diagnostics/GameTestReport.h',root/'OptiScaler/diagnostics/DiagnosticReport.h',root/'OptiScaler/diagnostics/FrameDropReport.h',root/'OptiScaler/menu/DiagnosticReportMenu.h',root/'OptiScaler/menu/menu_common.cpp',root/'tests/game_test_report.cpp',root/'tests/game_test_menu.cpp.in',root/'tests/game_test_review_boundaries.cpp',root/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp',Path(__file__)]
(a.out/'results.json').write_text(json.dumps(dict(commands=results,sources={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sources},portable_cpu_tested=True,windows_executed=False,gpu_executed=False),indent=2)+'\n')
raise SystemExit(any(x['exit_code'] for x in results))

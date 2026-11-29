#!/usr/bin/env python3
"""Exercise the production ZIP, privacy, bounds, file publication and worker gate.
Linux filesystem checks and CPU evidence are not Windows, DLL unload or GPU tests.
"""
from pathlib import Path
import argparse, hashlib, json, re, subprocess, zipfile

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args()
args.out.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parents[1]
binary=args.out/'diagnostic-report';results=[]
commands=[('compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-pthread','-I'+str(root/'OptiScaler'),
                     str(root/'tests/diagnostic_report.cpp'),'-o',str(binary)]),
          ('run',[str(binary),str(args.out/'files')])]
worker=(root/'OptiScaler/diagnostics/DiagnosticReportWorker.h')
if worker.exists():
    files=(root/'OptiScaler/diagnostics/DiagnosticReportFiles.h').read_text()
    handle=files[files.index('class FileHandle\n'):files.index('// Every parent')]
    code=worker.read_text();body=code[code.index('struct WorkerView'):code.rindex('} // namespace')]
    fixture=(root/'tests/diagnostic_report_worker.cpp.in').read_text().replace('@FILE_HANDLE@',handle).replace('@WORKER@',body)
    cpp=args.out/'worker.cpp';cpp.write_text(fixture);worker_binary=args.out/'diagnostic-worker'
    commands.extend([('worker_compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-pthread',
                                     '-I'+str(root/'OptiScaler'),str(cpp),'-o',str(worker_binary)]),
                     ('worker_run',[str(worker_binary)])])
for name,command in commands:
    r=subprocess.run(command,capture_output=True,text=True);log=r.stdout+r.stderr
    (args.out/(name+'.log')).write_text(log);record={'name':name,'exit_code':r.returncode,'command':command};results.append(record)
    m=re.search(r'PASS (\d+) diagnostic scenarios; (\d+) assertions',log)
    if not m:m=re.search(r'PASS (\d+) production worker ownership scenarios; (\d+) assertions',log)
    if m:record.update(scenarios=int(m[1]),assertions=int(m[2]))
    print(name,r.returncode,log[-4000:])
    if r.returncode:break
if all(r['exit_code']==0 for r in results):
    try:
        path=args.out/'files'/'Türkçe rapor [1].zip'
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None,'ZIP CRC verification'
            names=z.namelist();assert len(names)==len(set(names))
            for name in names:
                text=z.read(name).decode('utf-8')
                for private in ('Mustafa','MUSTAFA-PC','Çağrı Şen','özel renk','kişisel klasör'):
                    assert private not in text,(name,private)
            recorder=json.loads(z.read('gunlukler/olay-kaydi.json'))
            assert recorder['available'] is False and recorder['sdk_internal_cause']=='unknown'
            report=json.loads(z.read('Rapor.json'))
            assert 'Olay kaydı' in report['olay_kaydi'] and 'Olay kaydı' in z.read('SONUC.txt').decode()
            assert report['nr']['model']['sha256']=='a'*64
            assert report['bilesenler'][0]['sha256']=='b'*64
            hashes=z.read('SHA256SUMS.txt').decode().splitlines()
            for line in hashes:
                digest,name=line.split('  ',1)
                assert len(digest)==64 and hashlib.sha256(z.read(name)).hexdigest()==digest
            assert len(hashes)==len(names)-1,'every redacted entry has a full hash'
            assert all(i.flag_bits&0x800 for i in z.infolist()),'ZIP UTF8 filename flag'
        results.append({'name':'independent_python_zip_reader','exit_code':0,'entries':len(names)})
    except Exception as error:
        results.append({'name':'independent_python_zip_reader','exit_code':1,'error':str(error)});print(error)
sources=list((root/'OptiScaler/diagnostics').glob('*.h'))+[root/'tests/diagnostic_report.cpp',root/'tests/diagnostic_report_worker.cpp.in',
        root/'OptiScaler/menu/DiagnosticReportMenu.h',root/'OptiScaler/menu/ModelComparisonMenu.h',Path(__file__)]
(args.out/'results.json').write_text(json.dumps({'commands':results,'sources':{
    str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sources},
    'portable_cpu_tested':True,'windows_executed':False,'gpu_executed':False},ensure_ascii=False,indent=2)+'\n')
raise SystemExit(any(r['exit_code'] for r in results))

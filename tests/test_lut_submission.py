#!/usr/bin/env python3
"""LUT gerçek Submitted gövdesi; GPU/COM sınırları kontrollü CPU nesneleridir."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
repo=Path(__file__).resolve().parents[1];out=a.out.resolve()
if out.exists() and any(out.iterdir()):p.error('Boş veya yeni kanıt klasörü gerekli.')
out.mkdir(parents=True,exist_ok=True)
text=(repo/'OptiScaler/dlssnr/LemmyLutDx12.h').read_text();start=text.index('void Submitted(');end=text.index('\n // The external owner',start);body=text[start:end]
unit=out/'submitted.cpp';unit.write_text((repo/'tests/lut_submission.cpp.in').read_text().replace('// @PRODUCTION_SUBMITTED@',body))
records=[]
for name,cmd in [('compile',['c++','-std=c++20','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-misleading-indentation','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(repo/'OptiScaler'),str(unit),'-o',str(out/'test')]),('run',[str(out/'test')])]:
 result=subprocess.run(cmd,capture_output=True,text=True);(out/(name+'.log')).write_text(result.stdout+result.stderr)
 records.append({'name':name,'command':cmd,'exit_code':result.returncode});print(name,result.returncode,flush=True)
 if result.returncode:break
(out/'results.json').write_text(json.dumps({'commands':records,'production_body_sha256':hashlib.sha256(body.encode()).hexdigest(),'windows_executed':False,'gpu_executed':False},ensure_ascii=False,indent=2)+'\n')
sys.exit(int(any(r['exit_code'] for r in records)))

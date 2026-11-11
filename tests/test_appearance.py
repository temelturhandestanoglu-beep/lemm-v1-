#!/usr/bin/env python3
"""Gerçek profil/LUT/gösterim üretim başlıkları; yalnız taşınabilir CPU testleri."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();repo=Path(__file__).resolve().parents[1];out=args.out.resolve()
if out.exists() and any(out.iterdir()):parser.error('Yeni veya boş kanıt klasörü gerekli.')
out.mkdir(parents=True,exist_ok=True)
records=[]
names=['lut_layer_switch','lut_settings','mochizuki_named_profiles','mochizuki_profile_transaction','gpu_timing_display','mochizuki_result_preset']
for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
    for name in names:
        target=out/(name+'-'+mode)
        commands=[['c++','-std=c++20','-pthread','-Wall','-Wextra','-Werror',*flags,'-I'+str(repo/'OptiScaler'),str(repo/'tests'/(name+'.cpp')),'-o',str(target)],[str(target)]]
        for step,command in zip(['compile','run'],commands):
            result=subprocess.run(command,cwd=repo,capture_output=True,text=True)
            label=name+'-'+mode+'-'+step
            (out/(label+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
            records.append({'name':label,'command':command,'exit_code':result.returncode})
            print(label,result.returncode,flush=True)
            if result.returncode:break
source_paths=['OptiScaler/dlssnr/LemmyLut.h','OptiScaler/dlssnr/LemmyLutSettings.h',
              'OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h','OptiScaler/dlssnr/backend/MochizukiAppearanceKeys.inc',
              'OptiScaler/dlssnr/backend/MochizukiResultPreset.h','OptiScaler/telemetry/GpuTimingDisplay.h']
(out/'results.json').write_text(json.dumps({'commands':records,'windows_executed':False,'gpu_executed':False,
    'scope':'Üretim politika/ayrıştırma/gösterim kodu CPU üzerinde; dosya yayın hataları kontrollü adaptörle sınandı. Windows UI ve gerçek GPU sınaması değildir.',
    'source_sha256':{name:hashlib.sha256((repo/name).read_bytes()).hexdigest() for name in source_paths}},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
sys.exit(int(any(row['exit_code'] for row in records)))

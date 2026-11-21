#!/usr/bin/env python3
"""Dinamik MFG CPU davranış kanıtları; Windows/GPU/oyun testi değildir."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
p.add_argument('--out',type=Path,required=True)
a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve()
if out.exists() and any(out.iterdir()): p.error('Kanıt klasörü boş veya yeni olmalıdır.')
out.mkdir(parents=True,exist_ok=True)
records=[]
def block(text,signature):
    start=text.index(signature);left=text.index('{',start);end=left+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]

source=(repo/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text(encoding='utf-8')
begin=source.index('// Dynamic MFG: the Frame Gen setting')
end=source.index('\n        if (_framesToInterpolate != targetCount)',begin)
decision=source[begin:end]
publication='\n'.join(block(source,s) for s in ['XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource& source)',
    'bool XeFG_Dx12::QualifyPresentReceipt(',
    'bool XeFG_Dx12::PublishPresentStatus(', 'void XeFG_Dx12::PublishTelemetryPresent(',
    'void XeFG_Dx12::ResetPresentState()', 'void XeFG_Dx12::ClearPublishedContext()', 'void XeFG_Dx12::ResetPublishedState()'])
fixture=(repo/'tests/dynamic_mfg_runtime.cpp.in').read_text(encoding='utf-8')
unit=out/'runtime.cpp'
unit.write_text(fixture.replace('// @PRODUCTION_DECISION@',decision).replace('// @PRODUCTION_PUBLICATION@',publication),encoding='utf-8')
def run(name,command):
    cmd=[str(v) for v in command]
    r=subprocess.run(cmd,cwd=repo,capture_output=True,text=True)
    (out/(name+'.log')).write_text(r.stdout+r.stderr,encoding='utf-8')
    records.append({'name':name,'command':cmd,'exit_code':r.returncode})
    print(name,r.returncode,flush=True)
    return r.returncode==0

for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined']),('fast',['-O2','-ffast-math'])]:
    for name,source in [('behavior','dynamic_mfg_behavior.cpp'),('samples','dynamic_mfg_samples.cpp'),
                        ('telemetry-epoch','mfg_telemetry.cpp')]:
        exe=out/(name+'-'+mode)
        if run(name+'-'+mode+'-compile',['c++','-std=c++20','-pthread','-Wall','-Wextra','-Werror',*flags,
                repo/'tests'/source,'-o',exe]):
            run(name+'-'+mode+'-run',[exe])
    runtime=out/('runtime-'+mode)
    if run('runtime-'+mode+'-compile',['c++','-std=c++20','-pthread','-Wall','-Wextra','-Werror',*flags,
            '-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/xess/inc/xess_fg'),unit,'-o',runtime]):
        run('runtime-'+mode+'-run',[runtime])
sources=['OptiScaler/framegen/xefg/XeFG_DynamicCap.h','OptiScaler/framegen/xefg/XeFG_DynamicCount.h',
         'OptiScaler/framegen/xefg/XeFG_DynamicSamples.h','OptiScaler/framegen/xefg/XeFG_DynamicTiming.h',
         'OptiScaler/telemetry/MfgTelemetry.h','tests/mfg_telemetry.cpp',
         'OptiScaler/framegen/xefg/XeFG_Dx12.cpp','OptiScaler/framegen/xefg/XeFG_Dx12.h',
         'tests/dynamic_mfg_behavior.cpp','tests/dynamic_mfg_samples.cpp','tests/dynamic_mfg_runtime.cpp.in']
(out/'results.json').write_text(json.dumps({'commands':records,'windows_executed':False,'gpu_executed':False,
    'executed_production_body_sha256':hashlib.sha256((decision+publication).encode()).hexdigest(),
    'source_sha256':{s:hashlib.sha256((repo/s).read_bytes()).hexdigest() for s in sources}},
    ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
sys.exit(int(any(r['exit_code'] for r in records)))

"""One additional real standard Silver control. See evidence/2.1.23/silver/EK-PLAN.md."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from wave223 import BASE, WEIGHTS, SILVER, analyze, check, frames, sha
from look_cap223 import compile_test

PLAN='772729d28f3f007553e35e9e6772172e3cf42ff1589bddd64ff22c9e812d5e1d'
TRIAL='4ebfb22b77fc056c7f822276f3cc0caa01da74866b507f83e511594e5185cca7'
SHADER='renodx_look_compose.spv'


def prepare(lab,work):
    check(sha((BASE/'evidence/2.1.23/silver/EK-PLAN.md').read_bytes())==PLAN,'unregistered plan')
    run=lab/'result'
    analyze(run)
    build=json.loads((lab/'build.json').read_bytes())
    check((run/'build.json').read_bytes()==(lab/'build.json').read_bytes(),'capture build')
    check(sha((lab/'data/dlssnr-amd/dlssnr.bin').read_bytes())==SILVER,'standard Silver weights')
    check(os.environ.get('VK_INSTANCE_LAYERS')=='VK_LAYER_KHRONOS_validation'
          and os.environ.get('VK_LAYER_ENABLES')=='VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT'
          and Path(os.environ['VK_DRIVER_FILES']).resolve()==lab/'range/icd.json'
          and not any(k.startswith(('NR_IL_', 'SADE_', 'MOCHI_')) for k in os.environ),'environment')
    check(sha((lab/'large/build/trained').read_bytes())==build['build']['trained'],'host')
    shutil.copytree(lab/'spv',work/'spv')
    info=compile_test(work)
    check(info['trial']==TRIAL and info['original']==build['look']['original'],'cap')
    for path in (work/'spv').iterdir():
        if path.name!=SHADER:
            check(path.read_bytes()==(work/'capped'/path.name).read_bytes(),'second intervention')
    return dict(plan=PLAN, tool=sha(Path(__file__).read_bytes()), shader=info, source=build,
                parent=sha((run/'report.json').read_bytes()),files={})


def capture(lab,work,key,power,profile,report,out):
    pair=[]
    for trial in ('a','b'):
        folder=work/(key+trial)
        folder.mkdir()
        env=dict(os.environ, WAVE_PROFILE=str(profile),WAVE_DUAL='1',SADE_STRENGTH=str(power),
                 SADE_RGBA=str(folder/'final.rgba'))
        proc=subprocess.run([lab/'large/build/trained',lab/'data',work/'capped','silver','4'],
                            cwd=folder,env=env,timeout=900,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        log=proc.stdout
        check(not proc.returncode and not re.search(
            'Validation Error|Validation Warning|VUID-|SYNC-HAZARD|UNSUPPORTED|FAIL:',log),'runtime')
        check('model=Silver steps=153 extent=320x320' in log and log.count('TRAINED_SMOKE_PASS')==1
              and f'Sade slot=3 strength={power}' in log
              and 'measured subgroup=32 subgroups=1 shuffle-mask=ffffffff' in log,'graph')
        for t in range(4):
            calls=2 if t==0 else 1
            check(log.count(f'frame={t} calls={calls} dispatches={153*calls} cumulative_history={t} ')==1,'slot')
        stem=out/(key+trial)
        stem.with_suffix('.txt').write_text('\n'.join(x for x in log.splitlines() if x.startswith(
            ('model=', 'Sade slot=', 'measured subgroup=', 'frame=', 'TRAINED_SMOKE_PASS','CPU_ONLY ')))+'\n')
        for file,kind in [('stages.bin','.bin'),('final.rgba','.rgba')]:
            dest=stem.with_suffix(kind)
            shutil.move(folder/file,dest)
            report['files'][dest.name]=sha(dest.read_bytes())
        pair.append(read(stem))
        print(key,trial,'complete',flush=True)
    check(pair[0]==pair[1],'repeat divergence')
    return pair[0]


def read(stem):
    return tuple(stem.with_suffix(ext).read_bytes() for ext in ('.bin','.rgba'))


def score(key,base,trial):
    rows=[]
    for (t,off),(td,dual),(tk,k) in zip(*(frames(*v) for v in (*base,trial)),strict=True):
        check(t==tk==td and set(off)==set(dual)==set(k),'alignment')
        for plane in k:
            if plane not in ('look','SDR'):
                check(off[plane].tobytes()==dual[plane].tobytes()==k[plane].tobytes(),'upstream drift')
        check(dual['look'][...,3].tobytes()==k['look'][...,3].tobytes(),'guide')
        for plane in ('look','SDR'):
            code=lambda a: a[plane][...,:3].astype('d')
            f,b,v=map(code,(off,dual,k))
            for scene,y,center in [('still',slice(32,128),160),('moving',slice(208,288),144+t*8)]:
                for side,zone,ref in [('dark',slice(center-16,center),slice(center-80,center-48)),
                                      ('bright',slice(center,center+16),slice(center+48,center+80))]:
                    for name,a in [('off',f),('dual',b),('cap',v)]:
                        luminance=a[y]@WEIGHTS
                        error=luminance[:,zone]-np.median(luminance[:,ref],axis=1,keepdims=True)
                        lift=(a[y,zone]-f[y,zone])@WEIGHTS
                        changed=np.any(a!=b,axis=-1)
                        pos,x=np.indices(changed.shape)
                        outside=np.abs(x-np.where(pos<160,160,144+8*t)+.5)>16
                        rows.append([key,t,plane,scene,side,name,float(error.max()),float(error.min()),
                            float(np.maximum(error,0).sum()),float(-np.minimum(error,0).sum()),
                            float(lift.max()),float(lift.min()),float(np.maximum(lift,0).sum()),
                            float(-np.minimum(lift,0).sum()),int(changed.sum()),int(changed[outside].sum()),
                            int(changed[160:192,80:82].sum())])
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    lab=p.parse_args().directory.resolve()
    with tempfile.TemporaryDirectory(dir=lab) as folder:
        root=Path(folder)
        info=prepare(lab,root)
        out=lab/'cap-results'
        out.mkdir()
        table=[]
        for power in (2,3):
            for profile in (0,2):
                key=f'{power}-{profile}-'
                trial=capture(lab,root,key,power,profile,info,out)
                base=[read(lab/'result'/(key+name+'-a')) for name in ('off','dual')]
                table.extend(score(key+'cap',base,trial))
        check(len(table)==384,'incomplete')
        with (out/'cap.csv').open('w',newline='') as f:
            csv.writer(f,lineterminator='\n').writerows([
              'key frame plane scene side mode max min H D lift_max lift_min lift_H lift_D changed_full outside_full light_full'.split(),*table])
        info.update(csv=sha((out/'cap.csv').read_bytes()),processes=8,network_calls=40)
        (out/'result.json').write_text(json.dumps(info,indent=2)+'\n')
        print('PASS capture only',len(table))


if __name__=='__main__':
    main()

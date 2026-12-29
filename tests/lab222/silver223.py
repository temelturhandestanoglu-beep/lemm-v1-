"""Replay already rendered standard Silver V3 frames. No weights, no game, no Optimized claim."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import types

import numpy as np

from halo223 import BASE, program, run, sha, ydiff

BLOCKS='8bb2d7434e5489f8343a2138b3d175406759a7af'
FIXTURE='tests/lab222/blocks503/silver.py'


def measure(folder, dest):
    # Reuse the original validator, including both archive hashes, model identity and per-frame hashes.
    src=subprocess.check_output(['git','show',BLOCKS+':'+FIXTURE],cwd=BASE)
    helper=types.ModuleType('blocks503_silver')
    helper.__file__=str(BASE/FIXTURE)
    exec(compile(src,FIXTURE,'exec'),helper.__dict__)
    data=dict(helper.scenes(folder))
    dest.mkdir(parents=True,exist_ok=True)
    report=dict(source=BLOCKS,fixture=sha(src),tool=sha(Path(__file__).read_bytes()),weights=helper.SILVER,
                sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip(),
                pair=helper.PAIR,artifacts=helper.CASES,runs={})
    rows=[]
    for case in ['warm','cool']:
        clips=[data[f'silver_{case}_{obj}'] for obj in ['stripe','bare']]
        f,u=[np.stack([v[j] for clip in clips for v in clip]).astype('f') for j in [2,3]]
        first=np.stack([v[6] for v in clips[0]])
        second=np.zeros_like(first)
        second[1:]=first[:-1]
        control=np.stack([v[7] for v in clips[0]])
        y,x=np.indices(first.shape[1:])
        roi={}
        for t in range(8):
            col=x-(32+8*t)
            side=(y>=21)&(y<300)
            roi[t]=dict(first=first[t],second=second[t],control=control[t],
                        before=(col<0)&(col>=-16)&side,after=(col>=24)&(col<40)&side,
                        inside=(col>=0)&(col<24)&side)
        results={'input':u}
        for tag,shader in [('release','dxbc'),('source','hlsl')]+[(lab,program(lab)) for lab in 'ABC']:
            meta={}
            result=run(f,u,shader=shader,metadata=meta,fp16=True)
            if not np.array_equal(result,run(f,u,shader=shader,fp16=True)) or not np.array_equal(result[...,3],u[...,3]):
                raise ValueError('unstable result or alpha')
            results[tag]=result
            report['runs'][case+'-'+tag]=meta
        report[case+'_mismatched_source_dxbc']=int(np.any(results['source']!=results['release'],axis=-1).sum())
        # On the stripe itself a bare wall cannot serve as the correct colour.
        # Elsewhere report a relative comparison with an independently rendered wall.
        for tag,arr in results.items():
            for t in range(8):
                for region,mask in roi[t].items():
                    if not mask.any():
                        continue
                    diff=ydiff(arr[t],results['release'][t])[mask]
                    row=dict(case=case,tag=tag,frame=t,roi=region,n=int(mask.sum()),
                             changed=int(np.any(arr[t][mask]!=results['release'][t][mask],axis=-1).sum()),
                             brighter=int((diff>0).sum()),darker=int((diff<0).sum()),change_peak=float(abs(diff).max()))
                    if region!='inside':
                        err=ydiff(arr[t],u[t+8])[mask]
                        row.update(wall_H=float(np.maximum(0,err).sum()),wall_D=float(np.maximum(0,-err).sum()),
                                   wall_mae=float(abs(err).mean()),wall_peak=float(abs(err).max()))
                    rows.append(row)
    with (dest/'silver.csv').open('w',newline='') as out:
        table=csv.DictWriter(out,fieldnames=sorted(set().union(*(x.keys() for x in rows))),lineterminator='\n')
        table.writeheader()
        table.writerows(rows)
    (dest/'silver.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(rows),'paired measurements using standard Silver archives')


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('archives',type=Path)
    args.add_argument('output',type=Path)
    opts=args.parse_args()
    measure(opts.archives,opts.output)

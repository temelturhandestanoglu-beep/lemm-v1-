"""Auxiliary CPU reference for development materials. Link by exact frame hashes."""
from pathlib import Path
import argparse,gzip,json
import torch,numpy as np
import pnet
from game.proof import floats,codes
from identity import sha,encode
from . import acquire as a,annotate,paired


def auxiliary(folder,model):
    torch.set_num_threads(1)
    ref=pnet.load(model)
    rows=[]
    log=(folder/'run.log').read_text()
    for line in log.splitlines():
        if not line.startswith('pair '):continue
        play,n,tick=map(int,line.split()[1:4])
        if play not in annotate.TIMES:continue
        r=dict(play=play,frame=n,tick=tick,lighting='normal')
        im=a.images(folder,r)
        masks=annotate.regions(folder,r,im['X'])
        t=floats(im['T']).reshape(180,2,320,2,3).mean((1,3))
        x=floats(im['X'])
        pred=floats(codes(pnet.infer(ref,x)))
        r['regions']={k:paired.region_scores(m,pred,x,t) for k,m in masks.items()}
        r['mae']=paired.avg(abs(pred-t))
        rows.append(r)
    if [z['play'] for z in rows]!=annotate.TIMES:raise ValueError('incomplete')
    return dict(model=sha(model),rows=rows)


def check(d,report):
    for r in d['rows']:
        matches=[v for v in report['rows'] if all(v[k]==r[k] for k in
            ('frame','play','tick','lighting','hashes','alpha'))]
        if len(matches)!=1:raise ValueError('not the same game input and references')
        actual=matches[0]
        paired.validate(actual)
        for j,v in r['regions'].items():
            if (v['n'],v['X'])!=(actual['regions'][j]['n'],actual['regions'][j]['X']):
                raise ValueError('mask mismatch')
    return True


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('model',type=Path)
    p.add_argument('out',type=Path)
    z=p.parse_args()
    if z.out.parent.resolve()!=a.WORK.resolve() or not z.folder.resolve().is_relative_to(a.WORK):
        raise ValueError('private directory required')
    record=auxiliary(z.folder,z.model)
    with z.out.open('xb') as f:f.write(gzip.compress(encode(record),mtime=0))

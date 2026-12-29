"""Paired per-frame diagnostics. Never converts these software results into game acceptance."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from halo223 import WEIGHTS, controls, program, run, scenes, score, sha, synthetic, ydiff


def paired(c,u,b,k,mask,d,*,positive):
    if not all(v.ndim==3 and v.shape[-1]==4 and v.size for v in (c,u,b,k)):
        raise ValueError('expected RGBA')
    if mask.dtype!=np.bool_ or mask.any()!=positive or not np.isfinite(d).all() or mask.shape!=d.shape:
        raise ValueError('bad mask or geometry')
    if positive and not (ydiff(u,c)[mask]>0).any():
        raise ValueError('empty positive')
    if not np.array_equal(c[...,3],u[...,3]):
        raise ValueError('alpha mismatch in pair')
    r=score(c,u,b,k,mask,d)
    if r['BH']==0 and not np.array_equal(k,c):
        r['accepted']=0
    return r


def validate():
    f,c,u,m,d=synthetic(22301,'sdr8','straight',5,0,0,0,0,1)
    def replace_rgb(data):
        result=c.copy()
        result[...,:3]=data[...,:3]
        return result
    dark=c.copy()
    dark[m,:3]=0
    mutations={'noop':u,'bypass':f,'darken':c*.78,'blur':(c+np.roll(c,1,1))*.5,
               'black':dark,'shift':np.roll(c,3,1),'target':c}
    accepted={tag:bool(paired(c,u,u,replace_rgb(img),m,d,positive=True)['accepted']) for tag,img in mutations.items()}
    accepted['alternating']=all(paired(c,u,u,k,m,d,positive=True)['accepted'] for k in (c,u))
    _,_,rim,_,empty,dx=next(a for a in controls(22301) if a[0]=='rim')
    loss=rim.copy()
    loss[:,43:46,:3]=0
    accepted['real-light']=bool(paired(rim,rim,rim,loss,empty,dx,positive=False)['accepted'])
    if [tag for tag,ok in accepted.items() if ok]!=['target']: raise ValueError(accepted)
    for tag,x,y,mm in [('empty',u,c,empty),('no light',c,c,m),('wrong',u,c,~m),('NaN',u,c*np.nan,m),
                       ('inf',u,np.full_like(c,np.inf),m),('cropped',u,c[:-1],m),('RGB',u,c[...,:3],m)]:
        try: paired(c,x,u,y,mm,d,positive=True)
        except ValueError: accepted[tag]=False
        else: raise ValueError('escaped: '+tag)
    # The work order counterexample, H(U)=100 H(B)=20 H(K)=5 (common factor cancels).
    base=np.zeros((1,1,4),'f')
    q=base.copy()
    q[...,:3]=1
    ex=paired(base,q,q*.20,q*.05,np.ones((1,1),bool),np.zeros((1,1)),positive=True)
    if ex['accepted'] or not np.isclose(ex['GB'],75) or not np.isclose(ex['GU'],95):
        raise ValueError('wrong denominator')
    print('RGB-only controls',json.dumps(accepted), 'GB=75 GU=95 rejected',flush=True)


def rise(y,clean):
    # Only on horizontal scans normal to a straight vertical boundary.
    a,b=np.median(clean[:6]),np.median(clean[-6:])
    if abs(a-b)<.05: return None
    z=(y-a)/(b-a)
    def crossing(level):
        pairs=np.flatnonzero((z[1:]>=level)&(z[:-1]<level))
        if not pairs.size: return np.nan
        i=pairs[0]
        return i+(level-z[i])/(z[i+1]-z[i])
    return float(crossing(.90)-crossing(.10))


def describe(x,c,m,d,prev,straight):
    y=x[...,:3]@WEIGHTS
    wanted=c[...,:3]@WEIGHTS
    err=y-wanted
    rgb=x[...,:3].astype('d')
    delta=rgb-c[...,:3]
    gx,gy=np.diff(y,axis=1),np.diff(y,axis=0)
    y0=x.shape[0]//2
    cut=np.flatnonzero(np.diff(np.signbit(d[y0])))
    x0=int(cut[0])+1 if cut.size else x.shape[1]//2
    edge=y[y0,max(x0-8,0):x0+8]
    difference=delta-err[...,None]
    protected=~m
    stats=dict(rise10_90=rise(y[y0],wanted[y0]) if straight else None,
               contrast=np.ptp(edge),texture=np.mean(gx**2)+np.mean(gy**2),peak_gradient=np.max(abs(gx)),
               saturation=np.mean(np.ptp(rgb,axis=-1)),chroma_shift=np.linalg.norm(difference,axis=-1).max(),
               retained_lines=int(np.count_nonzero(np.abs(gx)>.12)),
               broken_rows=int(np.count_nonzero(np.max(abs(gx),axis=1)<.12)),
               protected_changes=int(np.any(delta[protected]!=0,axis=-1).sum()),
               newly_visible=0,trail_area=0,trail_H=0.,trail_D=0.,toward_old=0,reverse=0,
               stationary_drift=0.,jump=0.)
    if prev:
        last,last_c,old_d=prev
        exposed=(old_d<0)&(d>=0)
        old=last_c[...,:3]@WEIGHTS-wanted
        drift=err-ydiff(last,last_c)
        still=np.all(c[...,:3]==last_c[...,:3],axis=-1)
        stats.update(newly_visible=int(exposed.sum()),trail_area=int((err[exposed]!=0).sum()),
                     trail_H=np.maximum(0,err[exposed]).sum(),trail_D=np.maximum(0,-err[exposed]).sum(),
                     toward_old=int((err[exposed]*old[exposed]>0).sum()),reverse=int((err[exposed]*old[exposed]<0).sum()),
                     stationary_drift=abs(drift[still]).max(initial=0),jump=abs(drift).max())
    return stats


def replay(folder):
    meta=json.loads((folder/'92317-sdr8-Surface.json').read_text())
    cases=list(scenes(92317,'sdr8'))
    names,f,c,u,m,d=zip(*cases)
    f,c,u=map(np.stack,(f,c,u))
    if len(set(names))!=meta['frames'] or sha(f.tobytes()+u.tobytes())!=meta['input_sha256'] or \
        sha(c.tobytes())!=meta['target_sha256'] or sha(np.stack(m).tobytes())!=meta['mask_sha256']:
        raise ValueError('scene list or inputs changed')
    clean_names={p[0] for p in controls(92317)}
    rows=[]
    b=run(f,u)
    tracks={'C':c,'U':u,'B':b}
    for lab in ('A','B','C'):
        tracks['candidate-'+lab]=run(f,u,shader=program(lab))
    for tag,arr in tracks.items():
        if tag in meta['runs'] and sha(arr.tobytes())!=meta['runs'][tag]['output_sha256']:
            raise ValueError('not the original render: '+tag)
        accepted=0
        if tag.startswith('candidate'):
            with gzip.open(folder/f'92317-sdr8-Surface-{tag[-1]}.csv.gz','rt') as raw:
                src=list(csv.DictReader(raw))
            if len(src)!=len(names): raise ValueError('missing scenes')
        for i,name in enumerate(names):
            pos=name not in clean_names
            if tag.startswith('candidate'):
                r=paired(c[i],u[i],b[i],arr[i],m[i],d[i],positive=pos)
                q=src[i]
                if int(q['frame'])!=i or q['scene']!=name or any((q[k]!='' if v is None else float(q[k])!=v) for k,v in r.items()):
                    raise ValueError('bad score: '+tag+' '+name)
                accepted+=int(pos and r['accepted'] and r['GB'] is not None)
            prev=None
            if name.startswith('move-') and not name.endswith('-0'):
                prev=(arr[i-1],c[i-1],d[i-1])
            result=describe(arr[i],c[i],m[i],d[i],prev,name.startswith('straight-'))
            rows.append(dict(tag=tag,scene=name,frame=i,**result))
        if tag.startswith('candidate') and accepted!=meta[tag[-1]]['accepted']:
            raise ValueError('inconsistent verdict')
    with gzip.open(folder/'detail.csv.gz','wt',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print('PASS verified the full held-out SDR8 Surface render, scores and',len(rows),'measurements')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('folder',type=Path,nargs='?')
    args=cli.parse_args()
    validate()
    if args.folder:
        replay(args.folder)

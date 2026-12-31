"""Add game-only anti-overcorrection supervision without inventing missing motion."""
from pathlib import Path
import json,hashlib
import numpy as np
import torch
import game_target,train,gmnet as g,gmtrain as t,gmbank as bank
from screen.acquire import STANDARD,TRACK

BASE=g.pnet.ROOT/'.work/scene2/.work/trainAA'

def inputs(source=BASE):
    if set(game_target.TRAIN).intersection((*game_target.LEVELS,*STANDARD,*TRACK)):
        raise ValueError('overlap')
    rows=[]
    random=np.random.default_rng(2027)
    samples=[]
    for i,level in enumerate(game_target.TRAIN):
        folder=source/f'L{i}'
        a=json.loads((folder/'measure.json').read_bytes())
        if a['level']!=level or not a['valid']:raise ValueError('training capture')
        x,y=game_target.pairs(folder)
        f=g.features(x).contiguous().view(-1,27)
        indices=random.choice(len(f),size=1920,replace=False)
        target=torch.from_numpy(y.reshape(-1,3)[indices])
        samples.append((f[indices],target))
        rows.append(dict(level=level,n=len(indices),frames=len(x),x=bank.digest(x.tobytes()),y=bank.digest(y.tobytes())))
        if i%4==0:print('trainAA',i,flush=True)
    return torch.cat([f for f,y in samples]),torch.cat([y for f,y in samples]),rows

def augment(tr,raw,count):
    data,meta=tr
    features,targets,sources=raw
    n=16*count
    # Stratified: distinct draws per training family, missing D and V remain absent.
    idx=(torch.arange(16)[:,None]*1920+torch.arange(count)).flatten()
    if n>len(features):raise ValueError('training budget')
    extra={k:v.new_zeros((n,*v.shape[1:])) for k,v in data.items()}
    extra['f'][:,:27]=features[idx]
    extra['twin'][:,:27]=features[idx]
    extra['t']=extra['t0']=targets[idx]
    extra['family']=torch.div(idx,1920,rounding_mode='floor').float()+len(meta['families'])
    extra['limits'].fill_(1.)
    # No temporal, teacher or material supervision for this subset.
    packed={k:torch.cat([v,extra[k]]) for k,v in data.items()}
    identity=dict(primary=meta['sha'],sampler=g.sha(__file__),pairs=g.sha(game_target.__file__),
                  unique=count,train_only=sources,geometry='absent')
    return packed,dict(meta,sha=t.key(identity),source=dict(meta['source'],supplement=identity))

def trial(data,dev,raw,name,count,**cfg):
    args=t.config(name,flags=135,body=.001,stone=1.,metal=.85,**cfg)
    row=t.fit(args,augment(data,raw,count),dev)
    print(name,t.summary(row),flush=True)
    return row

def run():
    torch.set_num_threads(1)
    data,dev=map(bank.bank,('train','dev'))
    raw=inputs()
    runs=[]
    for n,amount in [('D26a',480),('D26b',1920)]:
        runs.append(trial(data,dev,raw,n,amount))
    if runs[-1]['dev']['summary']['light_reverse2']>0:
        runs.append(trial(data,dev,raw,'D26c',1920,tail=.3))
    return runs

if __name__=='__main__':run()

"""Local, training-only geometry capture and illumination-control experiment."""
import json,sys,tempfile,os
from types import SimpleNamespace
from pathlib import Path
import numpy as np
import torch
import gmnet as g, gmtrain as t, gmbank as b, train, game_target
from game.proof import floats
from screen import acquire,annotate
from stride.p17d3 import isolate
sys.path.insert(0,str(g.HERE/'live'))
import unified,gprobe

LEVELS=tuple(game_target.TRAIN[i] for i in (0,5,6,15))
DATA=g.WORK/'paired-train'
def required(v,reason):
    if not v:raise ValueError(reason)

def capture(folder,idx,level,home,port):
    # Enforce disjointness in this collector. Do not alter the dev protocol.
    required(level==LEVELS[idx] and level in game_target.TRAIN and
             level not in (*acquire.STANDARD,*acquire.TRACK,*game_target.LEVELS),'training map')
    rec=isolate(acquire)
    rec.STANDARD=LEVELS
    recorder=isolate(annotate)
    recorder.a=rec
    with port.g.display(port.g.env(port.SDK,folder/'server'),folder/'display',800,600) as display:
        unified.g.launch(home,folder/'run',display,level,paired=True,both=True)
    tmp=folder/'run'
    ref=SimpleNamespace(PINS={'Y':g.sha(home/'weights.lnr')},LABEL='D16')
    rows=recorder.capture(tmp,ref,level,True)
    all_f=[]
    all_t=[]
    rng=np.random.default_rng(2027+idx)
    for row in rows:
        images=rec.images(tmp,row)
        x=floats(images['X'])
        target=floats(images['T']).reshape(180,2,320,2,3).mean((1,3))
        a,old,stats,valid,groups=gprobe.read_geo(tmp,row['frame'])
        v=np.where(a[...,3:]>0,a[...,1:3],np.nan)
        geo=(a[...,0],v,old[...,0],a[...,3])
        required(valid.sum()>=64,'missing projected motion')
        f=g.features(x[None])
        u=g.geo(x[None],*(z[None] for z in geo))
        data=torch.cat([f,u],-1).reshape(-1,39)
        ids=rng.choice(len(data),2048,replace=False)
        all_f.append(data[ids].numpy())
        all_t.append(target.reshape(-1,3)[ids])
        row['geometry']=[b.digest(z.tobytes()) for z in geo]
        row['real_support']=int(valid.sum())
    return np.concatenate(all_f),np.concatenate(all_t),rows

def record():
    DATA.mkdir(exist_ok=True)
    port=unified.components()
    port.WORK=DATA/"build"
    model=g.HERE/'models/D16.lnr'
    home=port.install(model,'D16')
    info=port.verify(home)
    for i,level in enumerate(LEVELS):
        stamp=DATA/f'{i}.json'
        blob=DATA/f'{i}.npz'
        if stamp.exists():
            prior=json.loads(stamp.read_bytes())
            required(prior['package']==info['package'] and prior['hash']==g.sha(blob)
                     and prior['level']==level,'changed training order')
            continue
        try:
            with tempfile.TemporaryDirectory(dir=DATA) as tmp:
                f,target,rows=capture(Path(tmp),i,level,home,port)
            with (DATA/'part').open('wb') as out:np.savez_compressed(out,f=f,t=target)
            os.replace(DATA/'part',blob)
            required(port.verify(home)==info,'source changed')
            train.record(stamp,dict(package=info['package'],hash=g.sha(blob),level=level,rows=rows))
            print(i,level,[r['real_support'] for r in rows],flush=True)
        except Exception as e:
            with (DATA/'failures.jsonl').open('a') as log:print(json.dumps([i,level,type(e).__name__]),file=log)
            raise

def game_rows():
    x,y,ids=[],[],[]
    for i,name in enumerate(LEVELS):
        info=json.loads((DATA/f'{i}.json').read_bytes())
        path=DATA/f'{i}.npz'
        required(info['level']==name and info['hash']==g.sha(path),'map identity')
        with np.load(path,allow_pickle=False) as src:
            x.append(torch.from_numpy(src['f']))
            y.append(torch.from_numpy(src['t']))
        ids.append(dict(level=name,sha=info['hash'],model=info['package'],n=len(x[-1])))
    return torch.cat(x),torch.cat(y),ids

def extend(dataset,raw,weight):
    data,meta=dataset
    f,y,ids=raw
    # Equal mass per source map. No synthetic labels, guessed ages or fabricated t−1.
    idx=(torch.arange(4)[:,None]*6144+torch.arange(weight)).flatten()
    required(len(idx.unique())==len(idx) and max(idx)<len(f),'repeated observation')
    new={k:v.new_zeros((len(idx),*v.shape[1:])) for k,v in data.items()}
    new['f'][:,:39]=new['twin'][:,:39]=f[idx]
    new['t']=new['t0']=y[idx]
    new['limits'].fill_(1.)
    new['family']=torch.div(idx,6144,rounding_mode='floor').float()+len(meta['families'])
    source=dict(parent=meta['sha'],study=g.sha(__file__),maps=ids,unique_per_scene=weight)
    return {k:torch.cat((v,new[k])) for k,v in data.items()},dict(meta,sha=t.key(source),
                   source=dict(meta['source'],train_game=source))

def fit():
    tr,dev=map(b.bank,('train','dev'))
    raw=game_rows()
    for name,count,trust in [('D27a',2048,0.),('D27b',6144,0.),('D27c',6144,.6)]:
        cfg=t.config(name,flags=135,body=.001,stone=1.,metal=.85,trust=trust)
        row=t.fit(cfg,extend(tr,raw,count),dev)
        print(name,t.summary(row),flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['collect']:record()
    elif sys.argv[1:]==['fit']:fit()
    else:raise ValueError('collect or fit')

"""Matched full and one-lamp training. Never send counterfactual L or T to the model."""
import sys,tempfile,json,os,torch
import numpy as np
from pathlib import Path
from types import SimpleNamespace
import gmnet as g,gmtrain as t,gmbank,train,train_live as lab
from game.proof import floats
from screen import acquire,annotate
from stride.p17d3 import isolate
from train_live import required
import masked
ROOT=g.WORK/'train-masked'

def take(port,home,dir,i,both):
    level=lab.LEVELS[i]
    required(level in lab.game_target.TRAIN and
             level not in (*acquire.STANDARD,*acquire.TRACK,*lab.game_target.LEVELS),'data overlap')
    report=isolate(annotate)
    report.a=isolate(acquire)
    report.a.STANDARD=lab.LEVELS
    tmp=dir/'run'
    with port.g.display(port.g.env(port.SDK,dir/'server'),dir/'display',800,600) as display:
        lab.unified.g.launch(home,tmp,display,level,paired=True,both=both)
    rec=SimpleNamespace(PINS={'Y':g.sha(home/'weights.lnr')},LABEL='D16')
    rows=report.capture(tmp,rec,level,both)
    rng=np.random.default_rng(2027+i)
    samples=[]
    for r in rows:
        raw=acquire.images(tmp,r)
        x=floats(raw['X'])
        a,prev,info,valid,_=lab.gprobe.read_geo(tmp,r['frame'])
        required(valid.sum()>=64 and not info['mismatch_D'] and not info['mismatch_V'],f"geometry {valid.sum()} {info['mismatch_D']} {info['mismatch_V']}")
        v=np.where(a[...,3:]>0,a[...,1:3],np.nan)
        geo=(a[...,0],v,prev[...,0],a[...,3])
        screen=x[None]
        features=torch.cat([g.features(screen),g.geo(screen,*(z[None] for z in geo))],-1).reshape(-1,39)
        dual=[floats(raw[k]).reshape(180,2,320,2,3).mean((1,3)).reshape(-1,3) for k in 'TL']
        ids=rng.choice(len(features),2048,replace=False)
        samples.append(np.concatenate([features.numpy(),*dual],axis=1)[ids])
        r['geometry']=[gmbank.digest(z.tobytes()) for z in geo]
        r['support']=int(valid.sum())
    return rows,np.concatenate(samples)

def collect():
    ROOT.mkdir(exist_ok=True)
    port=masked.components()
    home=port.install(g.HERE/'models/D16.lnr','D16')
    info=port.verify(home)
    for j in range(8):
        i=j%4
        level=lab.LEVELS[i]
        dest=ROOT/(str(j)+'.json')
        if dest.exists():continue
        for attempt in range(3):
            try:
                with tempfile.TemporaryDirectory(dir=ROOT) as temp:
                    rows,data=take(port,home,Path(temp),i,j>=4)
                break
            except (ValueError,FileNotFoundError) as e:
                with (ROOT/'errors.jsonl').open('a') as f:print(json.dumps([j,attempt,str(e)[:80]]),file=f)
                if attempt==2:raise
        required(port.verify(home)==info,'wrong package')
        path=ROOT/(str(j)+'.npz')
        with (ROOT/'part').open('wb') as f:np.savez_compressed(f,samples=data)
        os.replace(ROOT/'part',path)
        train.record(dest,dict(both=j>=4,level=level,digest=g.sha(path),package=info['package'],rows=rows))
        print(level,len(data),float(abs(data[:,-6:-3]-data[:,-3:]).mean()),flush=True)

if __name__=='__main__' and sys.argv[1:]==['collect']:collect()

"""Deterministic counterexample mining after a verified failure."""
import json,torch,os
from pathlib import Path
from unittest.mock import patch
import pnet,pbank,ptrain,surfaces,train,gallery
from ptrain import HERE,WORK,config,key,sha,tag,avg
from pnet import load,features,r

# The open table is written after each measurement, never an exam.
def plan(rows):
    issues=[]
    for row in rows:
        if row['status']!='KALDI':continue
        for k,v in row['deficits'].items():
            if v>0:
                issues.append((v,k,row['model']))
    candidates=sorted(issues,reverse=True)
    done={(v['source'],v['hypothesis']) for v in rows if 'source' in v}
    tested={v['hypothesis'] for v in rows if 'source' in v}
    for _,k,source in candidates:
        if (source,k) in done or k in tested:continue
        return k,source
    return None

def cfg_for(k,source,model):
    # A different training distribution and learning constraint per failure mode.
    cfg=config('pending','Hard-example replay '+k,version=20,width=24,steps=400,helps='abcs',
               domain='gallery',init='repair',hypothesis=k,source=source,parent=tag(model))
    cfg['name']='repair-'+key({k:v for k,v in cfg.items() if k!='name'})[:12]
    return cfg

def recipe(cfg,meta):
    m,info=_recipe(cfg,meta)
    parent=weights(cfg['source'])
    if tag(parent)!=cfg['parent']:raise ValueError('parent')
    m.load_state_dict(load(parent).state_dict())
    info['parent']=tag(parent)
    info['objective']=tag(HERE/'challenge.py')
    return m,info

_recipe=ptrain.recipe
_losses=ptrain.losses

def weights(name):
    if Path(name).name!=name:raise ValueError('input')
    saved=HERE/'models'/(name+'.lnr')
    return saved if saved.is_file() else WORK/'runs'/name/'model.lnr'

@torch.no_grad()
def mine(data,cfg):
    model=load(weights(cfg['source']))
    ranks=[]
    for row in data.split(12):
        f=row[...,:27];t=row[...,54:57];mat,stable,age,edge=row[...,69:73].unbind(-1)
        d=model.parts(f)['delta']
        twin=model.parts(row[...,27:54])['delta']
        e=(f[...,:3]+d-t).abs().mean(-1)
        blink=(d-twin).abs().mean(-1)*stable
        q={'stone':e*(mat==5),'reverse':(-((d-twin)*row[...,60:63]).sum(-1)).relu()*(age>0),
           'contour':edge*d.abs().mean(-1),'stable':blink,'weak':d.abs().mean(-1)*((f[...,:3]-t).norm(dim=-1)<.01),
           'metal':e*(mat==4)}[cfg['hypothesis']]
        ranks.append(q)
    q=torch.cat(ranks)
    # Pair hard cases with a uniform replay half, preserving their twins and neighbors.
    order=torch.argsort(q,dim=1,descending=True,stable=True)[:,:128]
    ids=torch.cat([order,torch.arange(0,256,2).expand(len(q),128)],1)
    return data[torch.arange(len(q))[:,None],ids].contiguous(),int((q>0).sum())

def losses(m,row,cfg):
    terms,z=_losses(m,row[...,:135],cfg)
    d=z['delta'];x=row[...,:3];t=row[...,54:57]
    k=cfg['hypothesis']
    hard=(x+d-t).abs().mean(-1)[:,:128]
    if k in ('stone','metal'):
        terms['tail']=(.6,torch.topk(hard,32,dim=1).values.mean())
    elif k in ('stable','reverse'):
        diff=d-m.parts(row[...,27:54])['delta']
        u=row[...,60:63]
        a=diff.abs().mean(-1) if k=='stable' else (-(diff*u).sum(-1)).relu()
        terms['surface_replay']=(2.,avg(a,row[...,70]*(row[...,71]>0)))
    else:
        mask=row[...,72] if k=='contour' else ((x-t).norm(dim=-1)<.01).float()
        terms['risk']=(1.,avg(d.abs().mean(-1),mask))
    return terms,z

@torch.no_grad()
def assess(model):
    m=load(model)
    vals=[]
    for i in range(8):
        d=gallery.panel('dev',i,h=72,w=108,k=5)
        x=r.tensor(__import__('numpy').stack([d['x'],d['x0']]))
        z=m(x).clip(0,1).permute(0,2,3,1)
        stable=torch.from_numpy(d['stable'])
        t=torch.from_numpy(d['t'])
        a=torch.from_numpy(d['x'])
        e=(z[0]-t).abs().mean(-1)
        mask=torch.from_numpy(d['mat'])
        vals.append([float((z[0]-z[1]).abs()[stable].mean()),float(e[~stable].mean()),
              float(e[(mask==0)&stable].mean()),float(e[(mask==3)&stable].mean()),
              float((a-t).abs().mean()-e.mean())])
    return dict(zip(('stable','contour','wet_stone','polished_metal','gain'),torch.tensor(vals).mean(0).tolist()))

def step(cfg,data,meta):
    mined,count=mine(data,cfg)
    if not count:raise ValueError('no examples')
    meta=dict(meta,data=sha(mined.numpy().tobytes()))
    folder=WORK/'runs'/cfg['name']
    _,info=recipe(cfg,meta)
    if (folder/'training.json').is_file():
        log=json.loads((folder/'training.json').read_bytes())
        if log['task']!=key(info) or log['sha256']!=tag(folder/'model.lnr'):raise ValueError('stale job')
        result=dict(name=cfg['name'],task=key(info),model=log['sha256'])
    else:
        with patch.object(ptrain,'recipe',recipe),patch.object(ptrain,'losses',losses):
            result=ptrain.fit(cfg,mined,meta,folder)
    parent=assess(weights(cfg['source']))
    score=assess(folder/'model.lnr')
    deficits={k:score[k] for k in ('stable','contour') if score[k]>.001}
    decision=dict(model=cfg['name'],source=cfg['source'],hypothesis=cfg['hypothesis'],count=count,
              sha256=result['model'],task=result['task'],development=score,before=parent,
              status='KALDI' if deficits else 'BELİRSİZ',deficits=deficits,accepted=False)
    train.record(folder/'decision.json',decision)
    return decision

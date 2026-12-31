"""Physical counterfactual supervision. Gates do not see labels or experts at inference."""
from unittest.mock import patch
import torch,ptrain,pnet,relight,advanced,pbank
from ptrain import config,avg,HERE,tag,sha,WORK,key
from pnet import r
from torch.nn.functional import softplus
import json,contextlib

def trials():
    yield config('p09','Extra lamp layout and spectrum vs P07',version=20,steps=1200,helps='abcs',domain='relight')
    for name,mode in [('p10','factor'),('p10v','factor-visible'),('p10t','factor-transport')]:
        yield config(name,mode,version=15,width=48,steps=1200,helps='abcs',domain='relight',mode=mode)
    for name,mode in [('p11','smooth'),('p11n','local'),('p11s','interior')]:
        yield config(name,mode,version=20,width=24,cols=12 if mode=='local' else 24,steps=1200,
                     helps='abc',domain='relight',mode=mode)

_recipe=ptrain.recipe
_losses=ptrain.losses

def recipe(cfg,meta):
    m,info=_recipe(cfg,meta)
    mode=cfg.get('mode','')
    if mode.startswith('factor'):
        with torch.no_grad():
            if mode=='factor-transport':
                m.direct.load_state_dict(r.load(HERE.parent/'models/r52.lnr').direct.state_dict())
    elif mode:
        with torch.no_grad():
            q=r.load(HERE.parent/'models/r42.lnr').direct
            for part in ['a','b','cast']:getattr(m,part).load_state_dict(getattr(q,part).state_dict())
            for part in ['weight','bias']:
                v=getattr(m.out,part)
                v[:3].zero_()
                v[3:4]=getattr(q.light,part)
                v[4:6]=getattr(q.color,part)
    info.update(parent=sha(pnet.encode(m)),loss_source=tag(HERE/'targeted.py'))
    return m,info

def losses(m,row,cfg):
    terms,z=_losses(m,row,cfg)
    mode=cfg.get('mode','')
    if not mode:return terms,z
    f,f0,t,t0,u,limit,flags,fn,tn,fp,tp=row.split((27,27,3,3,3,6,6,27,3,27,3),-1)
    mat,stable,age,edge,same,moving=flags.unbind(-1)
    x=f[...,:3]
    if mode.startswith('factor'):
        # Contrast the two routes *against train T*, censor indistinguishable pixels.
        with torch.no_grad():
            d=((x+z['direct']).clip(0,1)-t).abs().mean(-1)
            b=((x+z['film']).clip(0,1)-t).abs().mean(-1)
            weight=((b-d).abs()*40).clamp(0,1)
            if mode!='factor':weight=weight*(1-edge)*(1-(age>0).float())
            vote=(b-d).sign()
        logit=(z['raw_gate'][...,0]-.5)*6
        terms['contrast']=(.045,avg(softplus(-logit*vote),weight))
    else:
        y=x+z['delta']
        # Couple to residual strength continuously to avoid learning a scene class.
        with torch.no_grad():
            gap=(t-x).abs().mean(-1)
            power=(gap/.055).clamp(0,1)
            keep=(gap<.006).float()
        terms['keep']=(.45,avg(z['delta'].abs().mean(-1),keep))
        terms['radiant']=(.5,avg((y-t).abs().mean(-1),power))
        if mode=='interior':
            terms['anchor']=(.22,avg((z['raw_gate'][...,0]-power).abs(),1-edge))
        terms['limit_free']=(.25,z['free'].abs().mean())
    return terms,z

def step(cfg,data,meta):
    folder=WORK/'runs'/cfg['name']
    m,ident=recipe(cfg,meta)
    if (folder/'training.json').exists():
        log=json.loads((folder/'training.json').read_bytes())
        if log['task']!=key(ident) or log['sha256']!=tag(folder/'model.lnr'):raise ValueError('identity')
        return None
    with patch.object(ptrain,'recipe',recipe),patch.object(ptrain,'losses',losses):
        return ptrain.fit(cfg,data,meta,folder)
if __name__=='__main__':
    with ptrain.exclusive():
        data,meta=relight.bank()
        for cfg in trials():print(step(cfg,data,meta),flush=True)

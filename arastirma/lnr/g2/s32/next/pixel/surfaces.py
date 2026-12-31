"""Disambiguate boundary transport from exposure using paired training panels."""
import torch,ptrain,pbank,pnet,gallery,json,train,os
from ptrain import tag,HERE,WORK,config,key,avg,sha
from unittest.mock import patch

def trials():
    for n,c,b in [('p12',24,'new'),('p12n',12,'new'),('p12c',6,'new'),('p13',24,'film'),('p13n',12,'film')]:
        yield config(n,'Occluder and illuminated twins with weak correction protection '+b+' '+str(c),
                     cols=c,init=b,version=20,width=24,steps=800,domain='gallery',helps='abcs')
def bank():
    data,meta=pbank.bank()
    cache=WORK/'panels.pt'
    doc=WORK/'panels.json'
    src=tag(HERE/'gallery.py')
    if not doc.exists():
        p=gallery.samples()
        tmp=cache.with_suffix('.part')
        torch.save(p,tmp)
        os.replace(tmp,cache)
        train.record(doc,dict(source=src,data=sha(p.numpy().tobytes()),file=tag(cache)))
    check=json.loads(doc.read_bytes())
    assert src==check['source'] and tag(cache)==check['file']
    p=torch.load(cache,weights_only=True)
    assert sha(p.numpy().tobytes())==check['data']
    # deterministic paired sampling: match one filmstrip to each train frame.
    rows=torch.cat([data,p[torch.arange(len(data))*13%len(p)]],-1)
    return rows,dict(data=sha(rows.numpy().tobytes()),source=dict(meta['source'],gallery=src,
                 panels=check['data'],surfaces=tag(HERE/'surfaces.py')))

_recipe=ptrain.recipe
_losses=ptrain.losses
def recipe(cfg,meta):
    m,info=_recipe(cfg,meta)
    if cfg['init']=='film':
        q=pnet.r.load(HERE.parent/'models/r42.lnr').film
        with torch.no_grad():
            for part in ['a','b','cast']:getattr(m,part).load_state_dict(getattr(q,part).state_dict())
            for part in ['weight','bias']:
                v=getattr(m.out,part)
                v[:1]=getattr(q.light,part);v[1:3]=getattr(q.color,part)
                v[3:6]=v[:3]
    info['parent']=sha(pnet.encode(m))
    return m,info
def losses(m,row,cfg):
    terms,z=_losses(m,row[...,:135],cfg)
    f,b,t,stable=row[...,135:].split((27,27,3,1),-1)
    x=f[...,:3]
    delta=m.parts(f)['delta']
    twin=m.parts(b)['delta']
    terms['panel']=(.55,(x+delta-t).abs().mean())
    terms['door']=(2.,avg((delta-twin).abs().mean(-1),stable[...,0]))
    terms['neutral']=(.4,avg(delta.abs().mean(-1),((x-t).abs().mean(-1)<.008).float()))
    edges=row[...,72]
    terms['contour']=(.35,avg(z['delta'].abs().mean(-1),edges))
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
        data,meta=bank()
        for cfg in trials():print(step(cfg,data,meta),flush=True)

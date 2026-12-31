"""Transport response vs shuttered decoy. Hidden inputs can never be supervised."""
import json,os,torch,numpy as np
from unittest.mock import patch
from field import probe
import pbank,pnet,ptrain,train,challenge
from ptrain import WORK,HERE,config,sha,tag,key,avg
from pnet import r,features
from game.proof import codes,floats

def prepare():
    frames=[]
    rng=np.random.default_rng(2027)
    for i in range(8):
        for kind in ('cue','decoy'):
            d=probe.pair('train',i,kind)
            points=np.stack([rng.choice(np.flatnonzero(d['mask']),256,replace=False) for _ in range(4)])
            for x in [d['x'],floats(codes(d['x']))]:
                f=features(r.tensor(x)).permute(0,2,3,1).flatten(1,2)
                target=torch.from_numpy(d['t'][1]-d['t'][0]).flatten(0,1)
                frames.append(torch.cat([f[0][points],f[1][points],target[points]],-1))
    return torch.cat(frames)

def bank():
    data,info=pbank.bank()
    cache=WORK/'cue.pt'
    doc=WORK/'cue.json'
    src=tag(HERE/'cue_train.py')
    if not doc.exists():
        panel=prepare()
        tmp=cache.with_suffix('.partial')
        torch.save(panel,tmp)
        os.replace(tmp,cache)
        train.record(doc,dict(file=tag(cache),data=sha(panel.numpy().tobytes()),src=src))
    m=json.loads(doc.read_bytes())
    if m['src']!=src or m['file']!=tag(cache):raise ValueError('cue recipe')
    panel=torch.load(cache,weights_only=True)
    if sha(panel.numpy().tobytes())!=m['data']:raise ValueError('cue data')
    rows=torch.cat([data,panel[torch.arange(len(data))*21%len(panel)]],-1)
    return rows,dict(data=sha(rows.numpy().tobytes()),source=dict(info['source'],cue=src))

def trials():
    for n,mode in [('p16','light'),('p16d','decoy'),('p17','both')]:
        yield config(n,'Disambiguate visible light and shutter '+mode,version=20,width=24,steps=400,
                     source='p07m',domain='lamp',extra='m',helps='abcs',mode=mode)

_recipe=ptrain.recipe
_losses=ptrain.losses
def recipe(cfg,meta):
    m,info=_recipe(cfg,meta)
    p=challenge.weights(cfg['source'])
    m.load_state_dict(pnet.load(p).state_dict())
    info['parent']=tag(p)
    return m,info

def losses(m,row,cfg):
    terms,z=_losses(m,row[...,:135],cfg)
    a,b,t=row[...,135:].split((27,27,3),-1)
    change=m.parts(b)['delta']-m.parts(a)['delta']
    err=(change-t).abs().mean(-1)
    s=(t.norm(dim=-1)>.0001).float()
    mode=cfg['mode']
    if mode!='decoy':terms['light']=(1.,avg(err,s))
    if mode!='light':terms['shutter']=(1.,avg(err,1-s))
    return terms,z

@torch.no_grad()
def evaluate(model):
    m=pnet.load(model)
    stats={}
    for k in probe.KINDS:
        rows=[]
        for i in range(8):
            d=probe.pair('dev',i,k)
            x,t,mask=d['x'],d['t'],d['mask']
            y=pnet.infer(m,x)
            delta=(y[1]-y[0])[mask]
            target=(t[1]-t[0])[mask]
            if k=='hidden' and not np.array_equal(x[0],x[1]):raise ValueError('hidden')
            rows.append(dict(response=float(abs(delta).mean()),target=float(abs(target).mean()),
                 signed_error=float(abs(delta-target).mean()),bound=float(abs(target).mean())/2 if k=='hidden' else 0.))
        stats[k]=rows
    return stats

def step(cfg,data,meta):
    root=WORK/'runs'/cfg['name']
    _,info=recipe(cfg,meta)
    if not (root/'training.json').exists():
        with patch.object(ptrain,'recipe',recipe),patch.object(ptrain,'losses',losses):
            ptrain.fit(cfg,data,meta,root)
    log=json.loads((root/'training.json').read_bytes())
    if log['task']!=key(info) or log['sha256']!=tag(root/'model.lnr'):raise ValueError('cue task')
    scores=evaluate(root/'model.lnr')
    result=dict(model=cfg['name'],sha256=log['sha256'],task=log['task'],development=scores,
                status='KALDI' if np.mean([r['response'] for r in scores['decoy']])>.001 else 'BELİRSİZ',accepted=False)
    train.record(root/'decision.json',result)
    return result

"""Sensor-aware wave of jobs. Independent training hair, wire, and ramp charts."""
import os,json,torch,numpy as np
from unittest.mock import patch
import pnet,ptrain,train,pbank,challenge
from game.proof import codes,floats
from ptrain import config,tag,sha,WORK,HERE,avg,key
from pnet import features,r
def wire(seed,h=84,w=104):
    rng=np.random.default_rng([8191,seed])
    y,x=np.mgrid[:h,:w]
    a=rng.uniform(-np.pi,np.pi)
    s=x*np.cos(a)+y*np.sin(a)
    bend=np.sin(y/14+seed*.17)*1.6
    width=rng.uniform(.32,2.4)
    wavelength=rng.uniform(8.,24.)
    phase=rng.uniform(0.,wavelength)
    c=rng.uniform(.001,.11,3);b=rng.uniform(.075,.87,3)
    bg=(b[None,None,:]*(1+.07*np.sin((y+x*.1)/11))[...,None]).clip(0,1)
    def frame(displacement):
        span=abs((s+bend+phase+displacement)%wavelength-wavelength*.5)
        cover=(.5+width/2-span).clip(0,min(1,width))
        return (bg+(c-bg)*cover[...,None]).astype('f')
    # Subpixel sweep and no foreground.
    return np.stack([frame(0.),frame(1.85),bg.astype('f')])

def prepare():
    rng=np.random.default_rng(947)
    blocks=[]
    for i in range(24):
        x=wire(i)
        q=floats(codes(x))
        f=features(r.tensor(np.concatenate([q,x]))).permute(0,2,3,1)
        picks=rng.choice(q.shape[1]*q.shape[2],256,replace=False)
        rows=f.flatten(1,2)[:,picks]
        blocks.append(torch.cat([rows[:3],rows[3:]],-1))
    return torch.cat(blocks)

def bank():
    data,meta=pbank.bank()
    path=WORK/'sensor.pt'
    doc=WORK/'sensor.json'
    src=tag(HERE/'sensor.py')
    if not doc.exists():
        charts=prepare()
        tmp=path.with_suffix('.part')
        torch.save(charts,tmp)
        os.replace(tmp,path)
        train.record(doc,dict(file=tag(path),data=sha(charts.numpy().tobytes()),src=src))
    rec=json.loads(doc.read_bytes())
    if src!=rec['src'] or rec['file']!=tag(path):raise ValueError('sensor source')
    charts=torch.load(path,weights_only=True)
    if sha(charts.numpy().tobytes())!=rec['data']:raise ValueError('sensor data')
    rows=torch.cat([data,charts[torch.arange(len(data))*17%len(charts)]],-1)
    return rows,dict(data=sha(rows.numpy().tobytes()),source=dict(meta['source'],sensor=src))
def trials():
    for k,v in [('p14','raw'),('p14q','coded'),('p14b','both'),('p15','agreement')]:
        yield config(k,'Train sensor precision '+v,version=20,steps=400,helps='abcs',domain='sensor',
                     source='p07m',mode=v,extra='m')
_recipe=ptrain.recipe
_losses=ptrain.losses
def recipe(cfg,meta):
    m,info=_recipe(cfg,meta)
    b=challenge.weights(cfg['source'])
    m.load_state_dict(pnet.load(b).state_dict())
    info['parent']=tag(b)
    return m,info
def losses(m,row,cfg):
    terms,z=_losses(m,row[...,:135],cfg)
    coded,raw=row[...,135:].split(27,-1)
    mode=cfg['mode']
    d=m.parts(coded)['delta'];u=m.parts(raw)['delta']
    if mode in ('raw','both'):terms['identity_linear']=(1.,u.abs().mean())
    if mode in ('coded','both','agreement'):
        x=coded[...,:3].clip(0,1)
        # Straight-through derivative only, quantization is applied exactly on forward.
        def code(z):
            v=z.clip(0,1)
            s=torch.where(v<=.0031308,12.92*v,1.055*v.clamp(min=.0031308)**(1/2.4)-.055)*255
            return (s+(s.round()-s).detach())/255
        terms['identity_screen']=(1.,(code(x+d)-code(x)).abs().mean())
    if mode=='agreement':terms['sensitivity']=(3.,(d-u).abs().mean())
    return terms,z
def step(cfg,data,meta):
    folder=WORK/'runs'/cfg['name']
    m,info=recipe(cfg,meta)
    if not (folder/'training.json').exists():
        with patch.object(ptrain,'recipe',recipe),patch.object(ptrain,'losses',losses):
            ptrain.fit(cfg,data,meta,folder)
    d=json.loads((folder/'training.json').read_bytes())
    path=folder/'model.lnr'
    if d['task']!=key(info) or d['sha256']!=tag(path):raise ValueError('sensor identity')
    scores=challenge.assess(path)
    out=dict(model=cfg['name'],sha256=tag(path),task=d['task'],development=scores,
        status='KALDI' if scores['gain']<-.001 else 'BELİRSİZ',accepted=False)
    train.record(folder/'decision.json',out)
    return out

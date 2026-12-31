"""Counteracting updates. Preserve the gradient of unchanged receivers while fitting light."""
import torch,ptrain,cue_train,challenge,json
from ptrain import HERE,tag,key,train,WORK
from unittest.mock import patch

def jobs(source='p07m'):
    for name,rule in (('p18','project'),('p18f','fixed-body')):
        yield ptrain.config(name,'Retain the twin direction during photometric training '+rule,
             source=source,mode='both',rule=rule,steps=400,helps='abcs',extra='m',version=20,width=24,domain='lamp')

def recipe(cfg,meta):
    m,info=cue_train.recipe(cfg,meta)
    if cfg['rule']=='fixed-body':
        m.a.requires_grad_(False);m.b.requires_grad_(False);m.cast.requires_grad_(False)
        # Retain the first weight as a probe. Optimizer hook below restores it.
        m.a.weight.requires_grad_(True)
    info.update(control_source=tag(HERE/'conflict.py'),trainable=[k for k,p in m.named_parameters()
                 if p.requires_grad and not (cfg['rule']=='fixed-body' and k=='a.weight')])
    return m,info

def project(base,extra):
    dot=base.dot(extra)
    length=base.dot(base)
    fraction=dot.clamp(max=0)/length.clamp(min=1.e-20)
    return -fraction*base,dot

def losses(m,row,cfg):
    terms,z=cue_train.losses(m,row,cfg)
    parameters=[p for p in m.parameters() if p.requires_grad]
    if cfg['rule']=='fixed-body':
        if not hasattr(m,'_fixed'):m._fixed=m.a.weight.register_hook(lambda g:torch.zeros_like(g))
        return terms,z
    direction=sum(w*f for k,(w,f) in terms.items() if k in ('twins','forward50','reverse52','temporal'))
    light=sum(w*f for k,(w,f) in terms.items() if k in ('light','shutter'))
    def gradient(v):
        parts=torch.autograd.grad(v,parameters,retain_graph=True,allow_unused=True)
        return torch.cat([(g if g is not None else torch.zeros_like(p)).flatten() for p,g in zip(parameters,parts)])
    correction,dot=project(gradient(direction),gradient(light))
    vec=torch.cat([p.flatten() for p in parameters])
    # Zero scalar on the forward pass, exact extra vector before clipping and Adam.
    terms['projection']=(1.,(vec-vec.detach()).dot(correction))
    terms['opposed']=(0.,(dot<0).float()+vec[0]*0)
    return terms,z

def step(cfg,data,meta):
    # Use the existing checkpoint schema and log the conflict adjustment norm.
    with patch.object(ptrain,'recipe',recipe),patch.object(ptrain,'losses',losses):
        root=WORK/'runs'/cfg['name']
        _,info=recipe(cfg,meta)
        if not (root/'training.json').exists():ptrain.fit(cfg,data,meta,root)
        t=json.loads((root/'training.json').read_bytes())
        if t['task']!=key(info) or tag(root/'model.lnr')!=t['sha256']:raise ValueError('job')
    panel=cue_train.evaluate(root/'model.lnr')
    s=challenge.assess(root/'model.lnr')
    z=dict(model=cfg['name'],sha256=t['sha256'],task=t['task'],development=panel,additional=s,
           status='KALDI' if s['gain']<-.001 or s['stable']>.001 else 'BELİRSİZ',accepted=False)
    train.record(root/'decision.json',z)
    return z

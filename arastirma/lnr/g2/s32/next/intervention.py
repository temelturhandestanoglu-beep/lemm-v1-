"""Paired field intervention with fixed direct expert and meter. Resume from verified draws."""
from pathlib import Path
import json,os
import torch,numpy as np
import radiance as r
from contextnet import stencil
from train import write,digest,record,checkpoint,recover
from field import probe,stage,audit
from game.proof import codes,floats

PARENT=r.HERE/'models/r17.lnr'
JOBS={'r28':(0.,0.),'r29':(.6,0.),'r30':(.6,2.)}
SOURCES=['intervention.py','field/probe.py','field/stage.py','field/audit.py',
         'train.py','frame.py','radiance.py','contextnet.py','photometry.py']
def key():
    return digest(b''.join((r.HERE/f).read_bytes() for f in SOURCES)+PARENT.read_bytes())

@torch.no_grad()
def prepare():
    net=r.load(PARENT)
    def paired(x,t,mask):
        a=r.tensor(x)
        f=stencil(a,9).permute(0,2,3,1)[:,mask]
        t=torch.from_numpy(t[:,mask])
        g=net.weight(a)[:,None].expand(-1,f.shape[1],-1)
        return torch.cat((f,t,g,net.direct.predict(f)[-1],net.film.predict(f)[-1]),-1)
    rows=[[],[],[]]
    for i in range(8):
        for k,kind in enumerate(('cue','decoy')):
            d=probe.pair('train',i,kind)
            for x in (d['x'],floats(codes(d['x']))):rows[k].append(paired(x,d['t'],d['mask']))
        d=stage.sequence('train',i)
        for j in (0,5,10,15,20):
            # Keep pixels paired across disocclusion only if the independent transport agrees.
            x=d['x'][j]
            b=d['x0'][j]
            t=d['t'][j]
            mask=~d['hud'][j]&(np.abs(x-b).max(-1)<1.e-6)
            if 't0' in d:mask&=(np.abs(t-d['t0'][j]).max(-1)<1.e-6)
            if not mask.any():raise ValueError('no support')
            mask&=(np.indices(mask.shape).sum(0)+j)%4==0
            rows[2].append(paired(np.stack([x,b]),np.stack([t,t]),mask))
    return [torch.cat(v,1) for v in rows]

def bank(work):
    import io
    keyfile=work/'data.json'
    if keyfile.exists():
        sig=json.loads(keyfile.read_bytes())
        raw=(work/'train.pt').read_bytes()
        if sig!={'recipe':key(),'data':digest(raw)}:raise ValueError('changed training input')
        return torch.load(io.BytesIO(raw),weights_only=True,map_location='cpu')
    values=prepare()
    buf=io.BytesIO()
    torch.save(values,buf)
    raw=buf.getvalue()
    write(work/'train.pt',raw)
    record(keyfile,dict(recipe=key(),data=digest(raw)))
    return values

def fit(data,out,name,steps=800,stop=None,seed=391):
    out.mkdir(exist_ok=True,parents=True)
    if stop is not None and not 0<stop<steps:raise ValueError('stop')
    cfg=dict(name=name,steps=steps,seed=seed,parent=digest(PARENT.read_bytes()),recipe=key(),
             data=[digest(z.numpy().tobytes()) for z in data],sizes=[z.shape[1] for z in data])
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    net=r.load(PARENT)
    opt=torch.optim.Adam(net.film.parameters(),lr=.0003)
    start=0
    curve=[]
    if (out/'resume.json').is_file():
        ck=recover(out,cfg)
        start=ck['step']
        if not 0<start<=steps or (stop and stop<=start):raise ValueError('step order')
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        torch.set_rng_state(ck['torch'])
        rng.bit_generator.state=ck['rng']
        curve=ck['curve']
    direction,stable=JOBS[name]
    for i in range(start+1,(stop or steps)+1):
        if i==steps*3//4:
            for g in opt.param_groups:g['lr']=.00008
        batch=torch.cat([q[:,rng.integers(q.shape[1],size=192)] for q in data],1)
        z=batch[:,torch.randperm(batch.shape[1])]
        f,t,g,a,b=torch.split(z,[27,3,1,3,3],-1)
        opt.zero_grad()
        status=net.film.predict(f)[-1]
        y=f[...,:3]+g*a+(1-g)*status
        err=y-t
        diff=err[1]-err[0]
        visible=(t[1]-t[0]).norm(dim=1)>.01
        terms=[err.abs().mean(),diff[visible].abs().mean(),diff[~visible].abs().mean(),
               (status-b).abs().mean(),(y-y.clamp(0,1)).abs().mean()]
        loss=sum(v*w for v,w in zip(terms,(1.,direction,stable,.45,.25)))
        if not loss.isfinite():raise ValueError('invalid gradient')
        loss.backward()
        opt.step()
        if i in (1,100,200,400,steps):
            curve.append(dict(step=i,mae_cue_decoy_prior_clip=[float(z.detach()) for z in terms]))
        if i%100==0 or i in (steps,stop):
            checkpoint(out,dict(config=cfg,step=i,model=net.state_dict(),optimizer=opt.state_dict(),
                           torch=torch.get_rng_state(),rng=rng.bit_generator.state,curve=curve))
    if stop:return None
    raw=r.encode(net)
    write(out/'model.lnr',raw)
    result=dict(config=cfg,curve=curve,sha256=digest(raw))
    record(out/'result.json',result)
    return result

def assess(path):
    m=r.load(path)
    return {mode:audit.evaluate(lambda x:r.infer(m,x) if mode=='fp32' else
                    floats(codes(r.infer(m,floats(codes(x)))))) for mode in ('fp32','srgb8')}

if __name__=='__main__':
    root=r.WORK/'intervene'
    root.mkdir(exist_ok=True)
    data=bank(root)
    for name in JOBS:
        home=root/name
        if (home/'result.json').exists():raise FileExistsError(home)
        fit(data,home,name)
        summary=assess(home/'model.lnr')
        record(home/'dev.json',summary)
        print(name,summary['fp32']['cue']['summary']['all']['gain'],flush=True)

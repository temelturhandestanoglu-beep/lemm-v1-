"""Local training and interruption-safe paired jobs, independent of the previous queue."""
import random, json, io, time, os, sys, contextlib, fcntl, math
from pathlib import Path
import numpy as np
import torch
import pnet,pbank,train
from pbank import tag,sha
from pnet import HERE,WORK,Pixel,encode,decode
from game.proof import codes,floats

BASE=dict(version=17,width=24,cols=24,helps='',seed=391,steps=400,weight='equal',extra='',domain='all')
def config(name,variable,**kw):
    return dict(BASE,**kw,name=name,variable=variable)

def jobs():
    yield config('p01','Train local selector with frozen R42 heads',version=15,width=48)
    yield config('p02','Shared frame gate, same loss as P01',version=16,width=48)
    yield config('p03','Joint shared trunk and scalar gate')
    yield config('p03d','One correction, no branch',version=18)
    yield config('p03c','Centre-only input to shared trunk',cols=6)
    yield config('p03s','Separate luminance and chroma gate',version=19)
    for key,help in [('p04','abc'),('p04a','bc'),('p04b','ac'),('p04c','ab'),('p04t','abcs')]:
        yield config(key,'Teacher subset '+help,helps=help)
    yield config('p05','Bounded free coordinates',version=20,helps='abcs')
    yield config('p05n','Local texture, no wide statistics',version=20,helps='abcs',cols=12)
    yield config('p05c','Centre input, rank support preserved',version=20,helps='abcs',cols=6)
    yield config('p06','Narrower shared trunk',version=20,width=12,helps='abcs')

def key(doc):
    return sha(json.dumps(doc,sort_keys=True,allow_nan=False).encode())

@contextlib.contextmanager
def exclusive():
    WORK.mkdir(parents=True,exist_ok=True)
    with (WORK/'writer.lock').open('a+') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def setup(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    random.seed(seed)
    torch.manual_seed(seed)
    np.random.seed(seed)

def recipe(cfg,meta):
    setup(cfg['seed'])
    m=Pixel(cfg['version'],cfg['width'])
    args={k:v for k,v in cfg.items() if k!='name'}
    return m,dict(intent='keep light and materials, reduce both trace directions',
        args=args,parent=sha(encode(m)),trainable=[k for k,p in m.named_parameters() if p.requires_grad],
        source={p:tag(HERE/p) for p in ('pnet.py','ptrain.py','pbank.py','ON-KAYIT.md')},
        device='cpu-fp32',optimizer='Adam',torch=str(torch.__version__),format='LNG3',split='train',
        measure='held-out dev frame samples + frozen regression veto',data=meta['data'],sources=meta['source'])

def avg(x,mask):
    return (x*mask).sum()/mask.sum().clamp(min=1)

def losses(m,row,cfg):
    f,f0,t,t0,u,limit,flags,fn,tn,fp,tp=row.split((27,27,3,3,3,6,6,27,3,27,3),-1)
    mat,stable,age,edge,same,moving=flags.unbind(-1)
    z=m.parts(f);d=z['delta']
    raw=f[...,:3]+d
    y=raw.clamp(0,1)
    error=y-t
    e=error.abs().mean(-1)
    gap=t-f[...,:3]
    y0=(f0[...,:3]+m.parts(f0)['delta']).clamp(0,1)
    change=y-y0
    trace=(change*u).sum(-1)
    lum=(error*error.new_tensor(pnet.r.REC)).sum(-1)
    spread=(change-(t-t0)).abs().mean(-1)
    clip=(raw-y).abs().mean()
    tie=avg(spread,stable)
    core=(error.square()+1e-6).sqrt().mean(-1)
    if cfg['weight']=='hard':
        means=torch.stack([avg(core,(mat==i).float()) for i in range(1,7)])
        risk=means.softmax(0).dot(means)*.3+means.max()*.7
        main=.5*core.mean()+.5*risk
    else:main=core.mean()
    terms={'radiance':(1.,main),'clip':(.2,clip),'twins':(1.,tie)}
    if m.version>=17:
        terms.update(luma=(.15,lum.abs().mean()),chroma=(.1,(error-lum[...,None]).abs().mean()),
            edge=(.15,avg(e,edge)),response=(.1,avg(spread,1-stable)))
    mask=((age>0).float()*stable)
    for flag,name,i,weight in [('a','light42',0,.45),('c','surface52',2,.45),('s','stone32',3,.55)]:
        if flag in cfg['helps']:
            allowed=(limit[...,i]<1).float()
            if i in (2,3):allowed=allowed*((mat==4)|(mat==5)).float()
            terms[name]=(weight,avg((e-limit[...,i]).relu(),allowed))
    if 'b' in cfg['helps']:terms['forward50']=(1.5,avg((trace-limit[...,4]).relu(),mask))
    if 'c' in cfg['helps']:terms['reverse52']=(1.5,avg((-trace-limit[...,5]).relu(),mask))
    if 'g' in cfg['extra']:
        yn=(fn[...,:3]+m.parts(fn)['delta']).clamp(0,1)
        terms['gradient']=(.45,((yn-y)-(tn-t)).abs().mean())
    if 'm' in cfg['extra']:
        yp=(fp[...,:3]+m.parts(fp)['delta']).clamp(0,1)
        jump=(error-(yp-tp)).abs().mean(-1)
        terms['temporal']=(.5,avg(jump,same*moving))
        terms['jump23']=(.35,avg(jump,same*(age==3)))
    if 'k' in cfg['extra']:
        terms['keep']=(.75,avg(e,(gap.norm(dim=-1)<.01).float()))
    return terms,z

def restore(folder,cfg):
    bad=[]
    for path in sorted(folder.glob('step*.json'),reverse=True):
        try:
            record=json.loads(path.read_bytes())
            if record['task']!=key(cfg):raise ValueError('recipe')
            path2=path.with_suffix('.pt')
            if tag(path2)!=record['sha']:raise ValueError('bytes')
            state=torch.load(path2,map_location='cpu',weights_only=True)
            if state['recipe']!=cfg or state['step']!=record['step'] or not state['adam']['state']:
                raise ValueError('state')
            return state,bad
        except (ValueError,KeyError,FileNotFoundError,OSError):
            bad.append(path.name)
    if bad:raise ValueError('no safe checkpoint')
    return None,[]

def save(folder,state):
    raw=io.BytesIO()
    torch.save(state,raw)
    data=raw.getvalue()
    d=sha(data)
    name='step%05d-'%state['step']+d
    path=folder/(name+'.pt')
    if path.exists() and tag(path)!=d:
        name+='-recovered'
        path=folder/(name+'.pt')
    train.write(path,data)
    train.record(folder/(name+'.json'),dict(step=state['step'],task=key(state['recipe']),sha=d))

def fit(cfg,data,meta,folder,stop=None):
    m,ident=recipe(cfg,meta)
    task=key(ident)
    folder.mkdir(parents=True,exist_ok=True)
    optim=torch.optim.Adam([p for p in m.parameters() if p.requires_grad],lr=.003)
    log=[];start=0;elapsed=0;order='';grads={}
    ck,bad=restore(folder,ident)
    if ck:
        m.load_state_dict(ck['model'])
        optim.load_state_dict(ck['adam'])
        torch.set_rng_state(ck['cpu'])
        np.random.set_state(('MT19937',np.array(ck['np'][0],dtype='uint32'),*ck['np'][1:]))
        random.setstate(ck['python'])
        start,log,order,elapsed,grads=[ck[k] for k in ('step','log','order','seconds','grads')]
    clock=time.monotonic()
    steps=cfg['steps']
    for i in range(start+1,(stop or steps)+1):
        if i==steps*3//4+1:optim.param_groups[0]['lr']=.0007
        ids=torch.randint(len(data),(6,))
        order=sha(order.encode()+ids.numpy().tobytes())
        row=data[ids]
        optim.zero_grad()
        terms,z=losses(m,row,cfg)
        if i in (1,steps//2,steps):
            param=m.selector[0].weight if m.version<=16 else m.a.weight
            g={k:float(torch.autograd.grad(v*w,param,retain_graph=True)[0].norm()) for k,(w,v) in terms.items()}
            grads[str(i)]={k:dict(norm=v,share=v/max(1e-12,sum(g.values()))) for k,v in g.items()}
        loss=sum(w*v for w,v in terms.values())
        if not torch.isfinite(loss):raise ValueError('loss')
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
        optim.step()
        with torch.no_grad():
            if m.version>=17:m.a.weight[:,cfg['cols']:].zero_()
            for p in m.parameters():
                if p.requires_grad:p.clamp_(-7.95,7.95)
            if i==1 or i%100==0 or i==steps:
                log.append(dict(step=i,total=loss.item(),raw={k:float(v) for k,(w,v) in terms.items()},
                            weight={k:w for k,(w,v) in terms.items()},gate_mean=float(z['gate'].mean()),
                            gate_std=float(z['gate'].std()),saturated=float(((z['gate']==1)|(z['gate']==0)).float().mean())))
        if i%400==0 or i in (steps,stop):
            ns=np.random.get_state()
            save(folder,dict(recipe=ident,step=i,model=m.state_dict(),adam=optim.state_dict(),
                cpu=torch.get_rng_state(),python=random.getstate(),np=[ns[1].tolist(),*ns[2:]],gpu=None,
                amp=False,lr_after=steps*3//4,order=order,seconds=elapsed+time.monotonic()-clock,log=log,grads=grads))
    if stop and stop<steps:return dict(state='paused',step=stop)
    raw=encode(m)
    if encode(decode(raw))!=raw:raise ValueError('model mismatch')
    train.write(folder/'model.lnr',raw)
    result=dict(name=cfg['name'],task=task,recipe=ident,sha256=sha(raw),steps=steps,
                seconds=elapsed+time.monotonic()-clock,order=order,log=log,grads=grads,rejected=bad,
                start=start,accepted=False)
    train.record(folder/'training.json',result)
    return dict(name=cfg['name'],task=task,model=sha(raw),start=start,loss=log[-1]['total'])

def advance(one=False):
    with exclusive():
        data,meta=pbank.bank()
        seen=set();progress=[]
        for cfg in jobs():
            root=WORK/'runs'/cfg['name']
            m,info=recipe(cfg,meta)
            identity=key(info)
            if identity in seen:continue
            seen.add(identity)
            if (root/'training.json').is_file():
                prev=json.loads((root/'training.json').read_bytes())
                if prev['task']!=identity or tag(root/'model.lnr')!=prev['sha256']:raise ValueError('invalid completed job')
                continue
            result=fit(cfg,data,meta,root)
            progress.append(result)
            train.record(WORK/'last.json',result)
            if one:break
        return progress

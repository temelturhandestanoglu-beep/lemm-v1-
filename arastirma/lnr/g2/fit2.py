"""Reproducible training and matched controls. Only train and dev are read here."""
from pathlib import Path
from copy import deepcopy
import gzip,json,time,resource
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from spatial import Net,sha,tensor,export,encode,predict
import scene2, measure2

class Control(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        self.first=nn.Conv2d({'pixel':3,'local':6,'center':9,'refit':9}[kind],12,1)
        self.mix=nn.Conv2d(12,12,1)
        self.out=nn.Conv2d(12,3,1)
        nn.init.uniform_(self.out.weight,-.04,.04)
        nn.init.zeros_(self.out.bias)
    def forward(self,x):
        z=x
        if self.kind!='pixel':
            p=F.pad(x,(1,1,1,1),'replicate')
            d=x-.25*(p[...,2:,1:-1]+p[...,:-2,1:-1]+p[...,1:-1,2:]+p[...,1:-1,:-2])
            z=torch.cat((x,d),1)
            if self.kind!='local':
                h,w=x.shape[-2:]
                if self.kind=='center': low=F.avg_pool2d(F.pad(x,(2,)*4,'replicate'),5,1)
                else: low=F.interpolate(F.avg_pool2d(F.pad(x,(0,-w%4,0,-h%4),'replicate'),4),scale_factor=4)[...,:h,:w]
                z=torch.cat((z,low),1)
        return x+self.out(self.mix(self.first(z).relu()).relu())

def make(kind):
    return Net(int(kind[1:])) if kind in ('s8','s16','s32') else Control(kind)
def digest(m):
    return sha(encode(m) if isinstance(m,Net) else nn.utils.parameters_to_vector(m.parameters()).detach().numpy().tobytes())
def npz(path):
    with np.load(path,allow_pickle=False) as z:return dict(z)
def dataset(root,split):
    if split not in ('train','dev'):raise ValueError('training split')
    result=[]
    for path in scene2.verify(split,root/split):
        d=npz(path)
        a=measure2.ages(d)
        mask=~d['hud']
        if split=='train': mask &= ~d['ambiguous']
        result.append((d['x'],d['t'],mask,(a==1)|(a==2)))
    return result
def fit_color(paths):
    gram=np.zeros((4,4))
    rhs=np.zeros((4,3))
    for path in paths:
        d=npz(path); mask=~d['hud']
        x=d['x'][mask].astype('d')
        v=np.column_stack((x,np.ones(len(x))))
        gram+=v.T@v;rhs+=v.T@d['t'][mask]
    return np.linalg.solve(gram,rhs)
def sample(data,rng,aligned):
    batch=[]
    for _ in range(4):
        d=data[rng.integers(len(data))]
        f,h,w=d[0].shape[:3]
        step=4 if aligned else 1
        j,i=[step*rng.integers((s-24)//step+1) for s in (h,w)]
        sel=(rng.integers(f),slice(j,j+24),slice(i,i+24))
        batch.append([a[sel] for a in d])
    x,t,mask,age=map(np.stack,zip(*batch))
    return tensor(x),tensor(t),torch.from_numpy(mask[:,None]),torch.from_numpy(age[:,None])
def objective(y,t,mask,age,drop):
    e=y-t
    l=(e*e.new_tensor([.2126,.7152,.0722])[None,:,None,None]).sum(1,keepdim=True)
    loss=e.new_tensor(0.)
    info={}
    def add(name,v,sel,w):
        nonlocal loss
        n=int(sel.sum())*v.shape[1]
        val=(v*sel).sum()/max(1,n)
        if drop!=name:loss=loss+w*val
        info[name]=[n,float(val.detach()) if n else None]
    add('robust',(e.square()+1e-6).sqrt()-.001,mask,1.)
    add('luma',l.abs(),mask,.25)
    add('chroma',(e-l).abs(),mask,.2)
    for k in (2,4):
        add('scale'+str(k),F.avg_pool2d(e,k).abs(),F.avg_pool2d(mask.float(),k)==1,.06)
    full=F.avg_pool2d(mask.float(),3,1,1)==1
    add('texture',(e-F.avg_pool2d(e,3,1,1)).abs(),full,.12)
    grad=(e[...,1:,1:]-e[...,1:,:-1]).abs()+(e[...,1:,1:]-e[...,:-1,1:]).abs()
    add('edge',grad*.5,mask[...,1:,1:]&mask[...,1:,:-1]&mask[...,:-1,1:],.15)
    high=F.max_pool2d(t,3,1,1);low=-F.max_pool2d(-t,3,1,1)
    add('overshoot',(y-high).relu()+(low-y).relu(),full&((high-low).amax(1,keepdim=True)>.03),.08)
    add('clip',(y-y.clamp(0,1)).abs(),mask,.15)
    add('reveal',e.abs(),mask&age,.2)
    return loss,info
@torch.no_grad()
def validation(m,data):
    return [float(np.abs(predict(m,x[:4])-t[:4])[mask[:4]].mean()) for x,t,mask,_ in data]
def train(data,dev,kind,seed,out,data_id,steps=400,aligned=False,drop='',stop=None,resume=False):
    out.mkdir(parents=True,exist_ok=resume)
    torch.manual_seed(seed);rng=np.random.default_rng(seed)
    m=make(kind)
    opt=torch.optim.Adam(m.parameters(),lr=.003)
    cfg=dict(kind=kind,seed=seed,steps=steps,aligned=aligned,drop=drop,data_id=data_id,lr=.003,
             params=sum(p.numel() for p in m.parameters()),initial=digest(m),initial_dev=validation(m,dev))
    start=0;best=1e9;best_at=0;elapsed=0.;log=[];best_state=None
    if resume:
        ck=torch.load(out/'last.pt',map_location='cpu',weights_only=True)
        if ck['cfg']!=cfg:raise ValueError('resume mismatch')
        m.load_state_dict(ck['model']);opt.load_state_dict(ck['opt'])
        rng.bit_generator.state=ck['rng'];torch.set_rng_state(ck['torch'])
        start,best,best_at,elapsed,log,best_state=[ck[k] for k in ('step','best','best_at','elapsed','log','best_state')]
    tic=time.monotonic()
    for i in range(start+1,steps+1):
        x,t,mask,age=sample(data,rng,aligned)
        opt.zero_grad()
        loss,info=objective(m(x),t,mask,age,drop)
        loss.backward()
        norm=nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        rec=dict(step=i,loss=float(loss.detach()),grad=float(norm),terms=info)
        log.append(rec)
        if i%40==0 or i==steps or i==stop:
            if i%40==0 or i==steps:
                rec['dev']=validation(m,dev)
                score=float(np.mean(rec['dev']))
                if score<best:
                    best=score;best_at=i;best_state=deepcopy(m.state_dict())
            elapsed_now=elapsed+time.monotonic()-tic
            torch.save(dict(cfg=cfg,step=i,model=m.state_dict(),opt=opt.state_dict(),rng=rng.bit_generator.state,
                       torch=torch.get_rng_state(),best=best,best_at=best_at,elapsed=elapsed_now,
                       log=log,best_state=best_state),out/'next.pt')
            (out/'next.pt').replace(out/'last.pt')
            if i==stop and i!=steps:return dict(step=i,paused=True)
    last=digest(m)
    m.load_state_dict(best_state)
    if isinstance(m,Net):export(m,out/'best.g2')
    else:np.savez(out/'best.npz',**{k:v.numpy() for k,v in m.state_dict().items()})
    if digest(m)==cfg['initial']:raise ValueError('no weight change')
    summary=dict(**cfg,last=last,best=digest(m),chosen=best_at,dev=best,final_dev=log[-1]['dev'],
                 pixels=steps*4*24**2,seconds=elapsed+time.monotonic()-tic,rss_kib=resource.getrusage(0).ru_maxrss,
                 checkpoint=sha((out/'last.pt').read_bytes()))
    (out/'curve.json.gz').write_bytes(gzip.compress(json.dumps(log,allow_nan=False).encode(),mtime=0))
    (out/'result.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    return summary

def plan():
    for seed in [391,947,2027]:
        for k in ['s8','s16','s32','refit','pixel']:
            yield k+str('-')+str(seed),dict(kind=k,seed=seed)
    for k in ('center','local'):yield k,dict(kind=k,seed=391)
    for k in ('refit','s8','s16','s32','pixel','local','center'):
        yield k+'-aligned',dict(kind=k,seed=391,aligned=True)
    for drop in ('','luma','chroma','scale2','scale4','texture','edge','overshoot','clip','reveal','robust'):
        yield 'short-'+(drop or 'full'),dict(kind='s8',seed=391,drop=drop,steps=80)

def study(root,out,resume=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(parents=True,exist_ok=resume)
    train_data,dev=[dataset(root,k) for k in ('train','dev')]
    identity=sha(b''.join((root/k/'manifest.json').read_bytes() for k in ('train','dev')))
    color=fit_color(scene2.verify('train',root/'train'))
    (out/'color.json').write_text(json.dumps(dict(data_id=identity,coef=color.tolist()),indent=2)+'\n')
    for name,cfg in plan():
        folder=out/name
        if (folder/'result.json').exists():
            if json.loads((folder/'result.json').read_text())['data_id']!=identity: raise ValueError('different data')
            continue
        result=train(train_data,dev,out=folder,data_id=identity,resume=resume and (folder/'last.pt').exists(),**cfg)
        print(name,result['dev'],result['chosen'],result['seconds'],flush=True)
if __name__=='__main__':
    import sys
    study(Path(sys.argv[1]),Path(sys.argv[2]),'--resume' in sys.argv)

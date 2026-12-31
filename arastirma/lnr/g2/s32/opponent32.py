"""A chroma response gated by brightness, expressed entirely as LNG2-2 kernels."""
from pathlib import Path
import sys
import numpy as np
import torch
import spatial,fit2,learn32 as l,light32
from identity import sha,digest,atomic,read,ROOT,ORIGINAL
NAMES=('g32','e32','u32')
@torch.no_grad()
def project(net):
    if net.w!=32:raise ValueError('paired 32 channels')
    a,b=net.first.weight.chunk(2)
    t=(a-b).mean(1,keepdim=True)*.5
    a.sub_(t)
    b.add_(t)
    a,b=net.first.bias.chunk(2)
    a.copy_((a+b)*.5)
    b.copy_(a)
    a,b=net.second.weight.chunk(2,1)
    a.copy_((a-b)*.5)
    b.copy_(-a)
    net.second.bias.zero_()
    net.head.bias.zero_()

def stripes(seed,i):
    rng=np.random.default_rng([seed,i,905])
    v,u=np.indices((24,24))-11.5
    theta,offset,width=[v[:,None,None] for v in (rng.uniform(-np.pi,np.pi,4),rng.uniform(-4,4,4),rng.uniform(.5,4,4))]
    d=u*np.cos(theta)+v*np.sin(theta)+offset
    d[::2]=width[::2]*.5-abs(d[::2])
    a,b=rng.uniform(.03,.96,(2,4,1,1,3))
    return spatial.tensor(a+(b-a)*np.clip(d+.5,0,1)[...,None])
def lines(y,x):
    e=y-x
    return e.abs().mean()+.5*(e.diff(dim=2).abs().mean()+e.diff(dim=3).abs().mean())

def run(root,out,kind,seed,data,dev,steps=400,stop=None):
    if kind not in NAMES or seed not in l.SEEDS:raise ValueError('recipe')
    folder=out/f'{kind}-{seed}'
    net=spatial.decode((ROOT/'models/s32.g2').read_bytes()).train()
    if kind!='u32':project(net)
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    opt=torch.optim.Adam(net.parameters(),lr=.001)
    cfg=dict(kind=kind,seed=seed,steps=steps,lr=.001,initial=fit2.digest(net),ancestor=ORIGINAL,script=sha(__file__),
             data=l.data_id(root),adam='new',penalty=.35 if kind!='g32' else 0.)
    fixed=spatial.tensor(light32.neutral()[:,18:42,36:60])
    base={k:t.detach().clone() for k,t in net.named_parameters()}
    start,curve,seq,grad=0,[],[],dict.fromkeys(base,0.)
    if folder.exists():
        ck=l.verify_checkpoint(folder,cfg)
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['adam'])
        torch.set_rng_state(ck['torch'])
        rng.bit_generator.state=ck['rng']
        start,curve,seq,grad=(ck[k] for k in ('step','curve','sequence','grad'))
    else:folder.mkdir(parents=True)
    for i in range(start+1,steps+1):
        x,t,mask,age=fit2.sample(data,rng,False)
        seq.append(digest(x.numpy().tobytes()+t.numpy().tobytes()))
        opt.zero_grad()
        main,_=fit2.objective(net(x),t,mask,age,'')
        neutral=(net(fixed)-fixed).abs().mean()
        line=stripes(seed,i)
        penalty=lines(net(line),line)
        loss=main+.15*neutral+cfg['penalty']*penalty
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        for k,v in net.named_parameters():grad[k]=max(grad[k],v.grad.abs().max().item())
        opt.step()
        if kind!='u32':project(net)
        if i%40==0 or i==1 or i==steps:
            curve.append(dict(i=i,loss=loss.item(),neutral=neutral.item(),line=penalty.item(),mae=fit2.validation(net,dev)))
        if i%40==0 or i==steps or i==stop:
            l.save_checkpoint(folder,dict(config=cfg,model=net.state_dict(),adam=opt.state_dict(),step=i,grad=grad,
                curve=curve,rng=rng.bit_generator.state,torch=torch.get_rng_state(),sequence=seq))
            if i==stop and i<steps:return dict(paused=i)
    changes={k:float((v.detach()-base[k]).abs().max()) for k,v in net.named_parameters()}
    if min(grad.values())<=0 or max(changes.values())<=0:raise ValueError('untrained')
    spatial.export(net,folder/'model.g2')
    r=dict(config=cfg,changes=changes,max_grad=grad,order=digest(''.join(seq).encode()),curve=curve,final=fit2.digest(net),
            dev=float(np.mean(curve[-1]['mae'])),checkpoint=sha(folder/'last.pt'))
    atomic(folder/'result.json',r)
    return r
def study(root,out,names=NAMES,seeds=l.SEEDS,steps=400):
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    data,dev=(l.load_data(l.paths(root,k)) for k in ('train','dev'))
    allruns={}
    for s in seeds:
        for k in names:
            v=run(root,out,k,s,data,dev,steps)
            allruns[f'{k}-{s}']=v
            print(k,s,v['final'][:12],v['dev'],v['order'][:14],flush=True)
    atomic(out/'summary.json',allruns)
    return allruns
if __name__=='__main__':
    import game_deps as deps
    study(*map(deps.private,sys.argv[1:]))

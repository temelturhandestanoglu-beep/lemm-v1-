"""Light32 matched trials. Versioned RNG/Adam state and topology-preserving exports."""
from pathlib import Path
import os,sys,hashlib,io
import numpy as np
import torch
import fit2,spatial,light32
from identity import ROOT,EV,HERE,WORK,ORIGINAL,digest,sha,read,atomic
SEEDS=[391,947,2027]
NAMES=('l32','fresh','p32','refit','pixel','pruned','student8')

@torch.no_grad()
def constrain(m):
    w=m.first.weight
    w.sub_(w.mean(1,keepdim=True))
    for layer in (m.first,m.second,m.head):layer.bias.zero_()

@torch.no_grad()
def prune(m):
    s=spatial.Net(8)
    j=m.head.weight.abs().sum((0,2,3)).topk(8).indices
    i=m.second.weight[j].abs().sum((0,2,3)).topk(8).indices
    for dst,v in ((s.first.weight,m.first.weight[i]),(s.first.bias,m.first.bias[i]),
                  (s.second.weight,m.second.weight[j][:,i]),(s.second.bias,m.second.bias[j]),
                  (s.head.weight,m.head.weight[:,j]),(s.head.bias,m.head.bias)):
        dst.copy_(v)
    return s

def paths(root,s):
    if s not in ('train','dev'):raise ValueError('no test data in trainer')
    files=light32.verify(s,root/s)
    if read(EV/(s+'.json'))!=read(root/s/'manifest.json'):raise ValueError('training signature mismatch')
    return files

def load_data(files):
    rows=[]
    for p in files:
        with np.load(p,allow_pickle=False) as d:
            mask=~(d['hud']|d['ambiguous'])
            rows.append((d['x'],d['t'],mask,np.isin(d['age'],[1,2])))
    return rows

def data_id(root):
    return digest(b''.join((root/k/'manifest.json').read_bytes() for k in ('train','dev')))

def init(kind,seed,root):
    torch.manual_seed(seed)
    net=spatial.decode((ROOT/'models/s32.g2').read_bytes())
    teacher=None
    if kind in ('fresh','pixel','refit'):
        torch.manual_seed(seed)
        net=fit2.make('s32' if kind=='fresh' else kind)
    if kind in ('pruned','student8'):
        path=root/f'p32-{seed}'
        if sha(path/'model.g2')!=read(path/'result.json')['final']:raise ValueError('teacher changed')
        teacher=spatial.decode((path/'model.g2').read_bytes())
        net=prune(teacher)
    if kind in ('p32','pruned','student8'):constrain(net)
    return net.train(),teacher

def save_checkpoint(folder,values):
    tmp=folder/'next.pt'
    torch.save(values,tmp)
    tmp.replace(folder/'last.pt')
    atomic(folder/'checkpoint.json',dict(sha=sha(folder/'last.pt'),step=values['step'],config=values['config']))

def verify_checkpoint(folder,cfg):
    rec=read(folder/'checkpoint.json')
    if rec['config']!=cfg or rec['sha']!=sha(folder/'last.pt'):raise ValueError('checkpoint digest or recipe')
    ck=torch.load(folder/'last.pt',map_location='cpu',weights_only=True)
    if ck['config']!=cfg or ck['step']!=rec['step'] or not ck['adam']['state'] or not ck['rng'] or not len(ck['torch']):
        raise ValueError('incomplete checkpoint')
    return ck

def fit(root,trial,kind,seed,data,dev,steps=400,stop=None):
    if kind not in NAMES or seed not in SEEDS:raise ValueError('unregistered trial')
    folder=trial/f'{kind}-{seed}'
    model,teacher=init(kind,seed,trial)
    initial=fit2.digest(model)
    rng=np.random.default_rng(seed)
    opt=torch.optim.Adam(model.parameters(),lr=.001)
    cfg=dict(data=data_id(root),kind=kind,initial=initial,seed=seed,steps=steps,lr=.001,
             adam='new',script=sha(__file__),teacher=None if teacher is None else fit2.digest(teacher))
    start=0
    log=[]
    sample_ids=[]
    grad={k:0. for k,_ in model.named_parameters()}
    baseline={k:t.detach().clone() for k,t in model.named_parameters()}
    if folder.exists():
        ck=verify_checkpoint(folder,cfg)
        model.load_state_dict(ck['model'])
        opt.load_state_dict(ck['adam'])
        rng.bit_generator.state=ck['rng']
        torch.set_rng_state(ck['torch'])
        start,log,grad,sample_ids=ck['step'],ck['curve'],ck['grad'],ck['sequence']
        if start==steps and (folder/'result.json').exists():
            r=read(folder/'result.json')
            if r['final']!=fit2.digest(model) or r['config']!=cfg:raise ValueError('summary mismatch')
            if isinstance(model,spatial.Net) and sha(folder/'model.g2')!=r['final']:raise ValueError('wrong exported model')
            return r
    else:folder.mkdir(parents=True)
    fixed=spatial.tensor(light32.neutral()[:,18:42,36:60])
    for i in range(start+1,steps+1):
        x,t,mask,age=fit2.sample(data,rng,False)
        sample_ids.append(digest(x.numpy().tobytes()+t.numpy().tobytes()))
        opt.zero_grad()
        y=model(x)
        loss,_=fit2.objective(y,t,mask,age,'')
        neutral=(model(fixed)-fixed).abs().mean()
        loss=loss+.15*neutral
        if kind=='student8':
            with torch.no_grad():target=teacher(x)
            loss=loss+.25*((y-target).abs()*mask).sum()/max(1,3*int(mask.sum()))
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        for k,v in model.named_parameters():grad[k]=max(grad[k],float(v.grad.abs().max()))
        opt.step()
        if kind in ('p32','pruned','student8'):constrain(model)
        if i%40==0 or i==steps or i==1:
            log.append(dict(i=i,loss=loss.item(),neutral=neutral.item(),norm=float(norm),
                            mae=fit2.validation(model,dev)))
        if i%40==0 or i==steps or i==stop:
            save_checkpoint(folder,dict(config=cfg,model=model.state_dict(),adam=opt.state_dict(),step=i,
                            curve=log,rng=rng.bit_generator.state,torch=torch.get_rng_state(),grad=grad,sequence=sample_ids))
            if i==stop and i<steps:return dict(paused=i)
    changes={k:float((v.detach()-baseline[k]).abs().max()) for k,v in model.named_parameters()}
    if not all(grad.values()) or not max(changes.values()):raise ValueError('no gradient or weight update')
    if isinstance(model,spatial.Net):spatial.export(model,folder/'model.g2')
    else:np.savez(folder/'model.npz',**{k:t.numpy() for k,t in model.state_dict().items()})
    r=dict(config=cfg,final=fit2.digest(model),order=digest(''.join(sample_ids).encode()),max_grad=grad,
           changes=changes,curve=log,pixels=steps*4*24*24,checkpoint=sha(folder/'last.pt'),dev=float(np.mean(log[-1]['mae'])))
    atomic(folder/'result.json',r)
    return r

def study(data,trial,seeds=SEEDS,names=NAMES):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train,dev=[paths(data,s) for s in ['train','dev']]
    trial.mkdir(parents=True,exist_ok=True)
    coef=fit2.fit_color(train)
    atomic(trial/'color.json',dict(data=data_id(data),matrix=coef.tolist()))
    a=load_data(train)
    # Control selection uses four frames of each family. Full reports score all frames.
    b=[(x[:4],y[:4],mask[:4],age[:4]) for x,y,mask,age in load_data(dev)]
    results={}
    for seed in seeds:
        orders=set()
        for name in names:
            info=fit(data,trial,name,seed,a,b)
            orders.add(info['order'])
            if len(orders)!=1:raise ValueError('different batch order')
            results[f'{name}-{seed}']=info
            print(seed,name,info['final'][:10],info['dev'],flush=True)
    atomic(trial/'learning.json',results)
    return results

if __name__=='__main__':
    import game_deps as g
    study(*[g.private(p) for p in sys.argv[1:]])

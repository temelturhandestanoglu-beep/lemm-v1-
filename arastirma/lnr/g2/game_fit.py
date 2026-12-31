"""Train on local rendering pairs only. No frame is serialized into the model or reports."""
import gzip,json,time,resource
from pathlib import Path
import numpy as np
import torch
import fast, fit2, spatial, game_target
from game.proof import codes,floats

def inputs(root,levels):
    data=[]
    report=[]
    for i,name in enumerate(levels):
        folder=root/f'L{i}'
        if (folder/'measure.json').exists():
            desc=json.loads((folder/'measure.json').read_text())
            if desc['level']!=name:raise ValueError('cross-split input')
        x,t=game_target.pairs(folder)
        mask=np.ones(x.shape[:-1],bool)
        data.append((x,t,mask,~mask))
        report.append(dict(level=name,x=spatial.sha(x.tobytes()),t=spatial.sha(t.tobytes()),shape=list(x.shape)))
    return data,report
def color(data):
    gram=np.zeros((4,4));rhs=np.zeros((4,3))
    for x,t,mask,_ in data:
        v=np.column_stack((x[mask],np.ones(mask.sum())))
        gram+=v.T@v;rhs+=v.T@t[mask]
    return np.linalg.solve(gram,rhs)

def train(data,dev,identity,seed,path,kind='fast',steps=400,resume=False,stop=None):
    path.mkdir(parents=True,exist_ok=resume)
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    net=fast.Fast() if kind=='fast' else fit2.make(kind)
    digest=lambda:spatial.sha(fast.encode(net)) if kind=='fast' else fit2.digest(net)
    opt=torch.optim.Adam(net.parameters(),lr=.003)
    cfg=dict(kind=kind,seed=seed,data_id=identity,lr=.003,steps=steps,initial=digest(),
             params=sum(v.numel() for v in net.parameters()))
    best=10;chosen=-1;best_state=None;curve=[];start=0;elapsed=0.
    if resume:
        state=torch.load(path/'last.pt',map_location='cpu',weights_only=True)
        if state['cfg']!=cfg:raise ValueError('resume configuration')
        net.load_state_dict(state['net']);opt.load_state_dict(state['opt'])
        rng.bit_generator.state=state['rng'];torch.set_rng_state(state['torch'])
        best,chosen,best_state,curve,start,elapsed=[state[k] for k in ('best','chosen','best_state','curve','step','elapsed')]
    begin=time.monotonic()
    for i in range(start+1,steps+1):
        x,t,_,_=fit2.sample(data,rng,False)
        opt.zero_grad()
        loss=((net(x)-t).square()+1e-8).sqrt().mean()
        loss.backward()
        norm=nn_clip(net)
        opt.step()
        row=dict(step=i,loss=loss.item(),norm=norm,valid=4*24**2)
        curve.append(row)
        if i%40==0 or i==stop or i==steps:
            if i%40==0 or i==steps:
                row['dev']=fit2.validation(net,dev)
                mean=float(np.mean(row['dev']))
                if mean<best:
                    best=mean;chosen=i;best_state={k:v.clone() for k,v in net.state_dict().items()}
            torch.save(dict(step=i,cfg=cfg,net=net.state_dict(),opt=opt.state_dict(),rng=rng.bit_generator.state,
                            torch=torch.get_rng_state(),best=best,chosen=chosen,best_state=best_state,curve=curve,
                            elapsed=elapsed+time.monotonic()-begin),path/'next.pt')
            (path/'next.pt').replace(path/'last.pt')
            if i==stop and stop<steps:return {'paused':i}
    last=digest()
    net.load_state_dict(best_state)
    if kind=='fast':fast.export(net,path/'best.g2')
    else:np.savez(path/'best.npz',**{k:v.numpy() for k,v in best_state.items()})
    report=dict(**cfg,seconds=elapsed+time.monotonic()-begin,rss_kib=resource.getrusage(0).ru_maxrss,
                chosen=chosen,dev=best,best=digest(),last=last,pixels=steps*4*24**2,
                checkpoint=spatial.sha((path/'last.pt').read_bytes()))
    (path/'curve.json.gz').write_bytes(gzip.compress(json.dumps(curve).encode(),mtime=0))
    (path/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def nn_clip(net):return float(torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True))
def study(folder,development,out,resume=False):
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
    training,train_ids=inputs(folder,game_target.TRAIN)
    dev,dev_ids=inputs(development,game_target.LEVELS)
    if {r['x'] for r in train_ids}&{r['x'] for r in dev_ids}:raise ValueError('split leakage')
    manifest=dict(train=train_ids,dev=dev_ids,color=color(training).tolist())
    identity=spatial.sha(json.dumps(manifest,sort_keys=True).encode())
    out.mkdir(parents=True,exist_ok=resume)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for kind in ['fast','refit','pixel']:
        for seed in (391,947,2027):
            dst=out/f'{kind}-{seed}'
            if (dst/'result.json').exists():
                if json.loads((dst/'result.json').read_text())['data_id']!=identity:raise ValueError('dataset changed')
                continue
            row=train(training,dev,identity,seed,dst,kind,resume=resume and (dst/'last.pt').exists())
            print(kind,seed,row['dev'],row['chosen'],flush=True)
if __name__=='__main__':
    import sys
    study(*map(Path,sys.argv[1:4]),resume='--resume' in sys.argv)

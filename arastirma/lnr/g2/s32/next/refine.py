"""Paired-twin refinement, fixed independent exposure meter. No validation labels backpropagate."""
import torch,numpy as np
from train import fingerprint,record,digest,write,recover,checkpoint
import radiance as r
from distribution import bank
from frame import Adaptive

def fit(data,seed=391,steps=1600,stop=None,tag='r14',trace=3.,point=False):
    out=r.WORK/(tag+'-'+str(seed))
    out.mkdir(exist_ok=True,parents=True)
    parent=r.HERE/'models/a13.lnr'
    cfg=dict(seed=seed,parent=digest(parent.read_bytes()),steps=steps,trace=trace,point=point,
             data=fingerprint(data),source=[digest((r.HERE/p).read_bytes()) for p in ('refine.py','frame.py','contextnet.py','train.py')])
    net=r.load(parent)
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    opt=torch.optim.Adam([*net.direct.parameters(),*net.film.parameters()],lr=.0008)
    groups,twins,dev=data
    start=0
    log=[]
    if (out/'resume.json').exists():
        ck=recover(out,cfg)
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        start=ck['step']
        log=ck['log']
        rng.bit_generator.state=ck['rng']
        torch.set_rng_state(ck['torch'])
    if point:
        def project():
            with torch.no_grad():net.direct.a.weight[:,6:].zero_()
        project()
    pool=[[np.flatnonzero(g[2].numpy()==k) for k in range(1,7)] for g in groups]
    for i in range(start+1,(stop or steps)+1):
        if i==3*steps//4:
            for g in opt.param_groups:g['lr']=.0002
        opt.zero_grad()
        losses=[]
        for expert,amounts in [(net.direct,[(0,320),(5,576)]),(net.film,[(1,640),(2,128),(4,192)])]:
            rows=[]
            for j,n in amounts:
                ids=np.concatenate([rng.choice(z,n//12) for z in pool[j]]+[rng.integers(len(groups[j][0]),size=n-6*(n//12))])
                rows.append([a[ids] for a in groups[j][:2]])
            x,t=map(torch.cat,zip(*rows))
            ix=rng.integers(len(twins[0]),size=192)
            aa,bb=[z[ix] for z in twins]
            f=torch.cat((x,aa,bb))
            d=expert.predict(f)[-1]
            y=x[:,:3]+d[:len(t)]
            e=y-t
            l=(e*e.new_tensor(r.REC)).sum(1,keepdim=True)
            diff=d[-384:-192]-d[-192:]
            clip=(y-y.clamp(0,1)).abs().mean()
            losses.append(torch.stack(((e.square()+1e-6).sqrt().mean(),.16*l.abs().mean(),
                         .12*(e-l).abs().mean(),.17*clip,trace*(diff.square()+1e-9).sqrt().mean())))
        loss=sum(q.sum() for q in losses)
        loss.backward()
        opt.step()
        if point:project()
        if i in (1,100,400,800,1200,steps):
            with torch.no_grad():
                summary={}
                for key,f,t,mat in dev:
                    part=net.direct if key=='ray' else net.film
                    e=(f[:,:3]+part.predict(f)[-1]-t).abs().mean(1)
                    summary.setdefault(key,[]).append([float(e.mean())]+[float(e[mat==k].mean()) if (mat==k).any() else np.nan for k in range(1,7)])
                score={k:np.nanmean(z,axis=0).tolist() for k,z in summary.items()}
                row=dict(step=i,expert_only=score,loss=[v.detach().tolist() for v in losses])
                log.append(row)
                print(tag,i,[round(z[0],6) for z in score.values()],float(losses[0][-1]/trace),flush=True)
                write(out/f'step{i}.lnr',r.encode(net))
        if i in (stop,steps) or i%400==0:
            checkpoint(out,dict(config=cfg,step=i,log=log,model=net.state_dict(),
                           optimizer=opt.state_dict(),rng=rng.bit_generator.state,torch=torch.get_rng_state()))
    if stop and stop<steps:return
    raw=r.encode(net)
    write(out/'model.lnr',raw)
    record(out/'result.json',dict(config=cfg,trace=log,sha256=digest(raw)))
    return net

if __name__=='__main__':
    b=bank()
    fit(b)
    fit(b,tag='r15',trace=1.,point=True)
    fit(b,tag='r16',trace=8.)

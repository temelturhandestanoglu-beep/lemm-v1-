"""Interventions on the meter and the film expert. Never read held-out inputs here."""
import torch, numpy as np
import torch.nn.functional as F
from train import write,record,digest,checkpoint,recover,fingerprint
from calibrate import gathered
from distribution import bank
import radiance as r

def fit(data,tag,steps=2400,seed=391,stop=None):
    parent={'r22':'r17','r23':'r22','r24':'r23','r25':'r23'}[tag]
    path=r.HERE/'models'/(parent+'.lnr') if tag=='r22' else r.WORK/(parent+'-'+str(seed))/'model.lnr'
    net=r.load(path)
    out=r.WORK/(tag+'-'+str(seed))
    out.mkdir(exist_ok=True,parents=True)
    rng=np.random.default_rng(seed)
    torch.manual_seed(seed)
    head={'r22':net.measure,'r23':net.film,'r24':net.direct,'r25':net.direct}[tag]
    meter=tag=='r22'
    inputs=[digest(x.numpy().tobytes()) for x in data] if meter else fingerprint(data)
    cfg=dict(seed=seed,tag=tag,steps=steps,inputs=inputs,parent=digest(path.read_bytes()),
             source=[digest((r.HERE/p).read_bytes()) for p in ['robust.py','contextnet.py','photometry.py','frame.py','radiance.py','train.py']])
    opt=torch.optim.Adam(head.parameters(),lr=.004 if meter else .001)
    start=0
    log=[]
    if (out/'resume.json').is_file():
        ck=recover(out,cfg)
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        rng.bit_generator.state=ck['rng']
        torch.set_rng_state(ck['torch'])
        start=ck['step']
        log=ck['log']
    if not meter:
        groups,twins,dev=data
        pools=[[np.flatnonzero(g[2].numpy()==k) for k in range(1,7)] for g in groups]
        bound={'r23':6,'r24':9,'r25':6}[tag]
        with torch.no_grad():head.a.weight[:,bound:].zero_()
    for step in range(start+1,(stop or steps)+1):
        if step==steps*3//4:
            for g in opt.param_groups:g['lr']*=.25
        opt.zero_grad()
        if meter:
            a=torch.cat([t[torch.randint(len(t),(n,))] for t,n in zip(data,(16,12,4))])
            j=torch.arange(32)[:,None]
            idx=torch.randint(1024,(32,256))
            x=a[j,torch.randint(2,(32,1))*2,idx]
            y=a[j,torch.randint(2,(32,1))*2+1,idx]
            # Color and size of a foreground patch are randomized independently of light.
            patch=torch.rand(32,1,3)**2
            u=torch.where(torch.rand(32,256,1)<torch.rand(32,1,1)*.16,patch,y)
            z=head(torch.cat([x,y,u])).view(3,32)
            sign=torch.where(torch.arange(32)<16,1.,-1.)
            loss=F.softplus(-z*sign*3).mean()+.14*(z[-1]-z[0]).abs().mean()+.25*(z[1]-z[0]).abs().mean()
            stats=[(z*sign<=0).float().mean(),(z[2]-z[0]).abs().mean()]
        else:
            batches=[]
            for j,n in ([(1,768),(2,128),(4,128)] if tag=='r23' else [(0,384),(5,640)]):
                counts=[n//12]*6
                if tag=='r25':counts[4]=n//5
                ids=np.r_[np.concatenate([rng.choice(v,c) for v,c in zip(pools[j],counts)]),
                          rng.integers(len(groups[j][0]),size=n-sum(counts))]
                batches.append([q[ids] for q in groups[j][:2]])
            x,t=map(torch.cat,zip(*batches))
            ii=rng.integers(len(twins[0]),size=256)
            a,b=[q[ii] for q in twins]
            p=head.predict(torch.cat((x,a,b)))[-1]
            y=x[:,:3]+p[:len(t)]
            e=y-t
            l=(e*e.new_tensor(r.REC)).sum(1,keepdim=True)
            delta=p[-512:-256]-p[-256:]
            loss=(e.square()+1.e-6).sqrt().mean()+.16*l.abs().mean()+.12*(e-l).abs().mean()
            loss=loss+.17*(y-y.clamp(0,1)).abs().mean()+4*(delta.square()+1e-9).sqrt().mean()
            stats=[e.abs().mean(),delta.abs().mean()]
        loss.backward()
        opt.step()
        with torch.no_grad():
            if not meter:head.a.weight[:,bound:].zero_()
            for p in head.parameters():p.clamp_(-7.95,7.95)
        if step in (1,400,1000,1800,steps):
            row=dict(step=step,loss=float(loss.detach()),components=[float(k.detach()) for k in stats])
            print(tag,row,flush=True)
            log.append(row)
        if step in (steps,stop) or step%400==0:
            checkpoint(out,dict(config=cfg,step=step,model=net.state_dict(),optimizer=opt.state_dict(),
                           rng=rng.bit_generator.state,torch=torch.get_rng_state(),log=log))
    if stop and stop<steps:return
    raw=r.encode(net)
    write(out/'model.lnr',raw)
    record(out/'result.json',dict(sha256=digest(raw),log=log,config=cfg))
    return net

if __name__=='__main__':
    fit(gathered(),'r22')
    data=bank()
    for tag in ['r23','r24','r25']:fit(data,tag)

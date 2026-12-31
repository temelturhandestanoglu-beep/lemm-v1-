"""Compare separate transport regressions and a classifier using only current RGB."""
from train import torch,np,r,record,digest,fingerprint
from distribution import bank
from contextnet import Context
from torch import nn
from torch.nn import functional as F
def fit(data,v=12,seed=391,steps=1800):
    groups,twins,dev=data
    out=r.WORK/f'expert-{seed}'
    out.mkdir(exist_ok=True)
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    a,b=Context(v),Context(v)
    gate=nn.Sequential(nn.Linear(24,32),nn.ReLU(),nn.Linear(32,16),nn.ReLU(),nn.Linear(16,1))
    models=nn.ModuleList([a,b,gate])
    opt=torch.optim.Adam(models.parameters(),lr=.003)
    trace=[]
    def forward(f):
        logit=gate(f[:,:24])
        ca=a.predict(f)[2]
        cb=b.predict(f)[2]
        g=(.5+logit*.25).clamp(0,1)
        return logit,ca,cb,ca*g+cb*(1-g)
    for i in range(1,steps+1):
        if i==1300:
            for group in opt.param_groups:group['lr']=.0007
        opt.zero_grad()
        draw=[]
        for slot,n in [(0,256),(5,512),(1,512),(2,128),(4,192)]:
            row=groups[slot]
            ix=rng.integers(len(row[0]),size=n)
            draw.append([q[ix] for q in row[:2]])
        x,t=map(torch.cat,zip(*draw))
        j=rng.integers(len(twins[0]),size=192)
        q=torch.cat([x,twins[0][j],twins[1][j]])
        logit,aa,bb,mix=forward(q)
        d=torch.cat([aa[:768],bb[768:len(t)]])
        e=x[:,:3]+d-t
        lab=(torch.arange(len(t))<768).float()[:,None]
        transport=F.binary_cross_entropy_with_logits(logit[:len(t)],lab)
        tie=(mix[-384:-192]-mix[-192:]).abs().mean()
        loss=(e.square()+1e-6).sqrt().mean()+.025*transport+tie*min(.8,i*.00075)
        loss.backward()
        opt.step()
        if i in (100,400,800,1200,1800):
            with torch.no_grad():
                row={}
                for name,f,y,mat in dev:
                    logit,a0,b0,y0=forward(f)
                    row.setdefault(name,[]).append([float((f[:,:3]+d-y).abs().mean()) for d in [a0,b0,y0]]+
                        [float((logit>0).float().mean()),float(((f[:,:3]+y0-y)[mat==4]).abs().mean())])
                score={k:np.mean(values,0).tolist() for k,values in row.items()}
                trace.append(dict(step=i,score=score,tie=float(tie),classification=float(transport)))
                print(i,score,flush=True)
    torch.save(models.state_dict(),out/'experts.pt')
    record(out/'result.json',dict(steps=steps,seed=seed,version=v,data=fingerprint(data),curve=trace,
                                  sha256=digest((out/'experts.pt').read_bytes())))
if __name__=='__main__':fit(bank())

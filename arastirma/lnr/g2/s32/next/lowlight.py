"""Relight native train surfaces under low exposure and unrelated occlusion."""
from train import record,digest,write,fingerprint
from distribution import bank
import torch,numpy as np
import radiance as r
from temporal import evaluate as test
from contextnet import stencil

@torch.no_grad()
def locate(m):
    d=test.episode(5,'fp32')
    mask=torch.from_numpy(d['occluded'])
    def one(key):
        x=r.tensor(d[key])
        f=stencil(x,9)
        z=m.layers(x)[-1].permute(0,2,3,1)[mask]
        return dict(weight=m.weight(x).flatten().tolist(),support=float(f[:,24][mask].mean()),
                    residual=float(z.abs().mean()),peak=float(z.abs().max()))
    return {k:one(k) for k in ('x','x0')}

def run():
    b=bank()
    meta=fingerprint(b)
    root=r.WORK/'lowlight'
    root.mkdir(exist_ok=False)
    parent=r.HERE/'models/r32.lnr'
    direct=r.HERE/'models/r17.lnr'
    n=r.load(parent)
    record(root/'dark.json',locate(n))
    # Only train. Keep the common meter and compare the metal-strong direct expert.
    for name,penalty in [('r37',0.),('r38',.3),('r39',1.5)]:
        m=r.load(parent)
        m.direct.load_state_dict(r.load(direct).direct.state_dict())
        torch.manual_seed(391)
        opt=torch.optim.Adam(m.film.parameters(),lr=.00035)
        trace=[]
        for i in range(1,1001 if penalty else 1):
            if i==750:opt.param_groups[0]['lr']=.0001
            opt.zero_grad()
            rows=[]
            for j,size in [(1,512),(4,384),(2,128)]:
                a,t=b[0][j][:2]
                ix=torch.randint(len(a),(size,))
                rows.append([a[ix],t[ix]])
            x,t=map(torch.cat,zip(*rows))
            # Scale irradiance before the common v/(1+v) mapping on field data only.
            exposure=.025+torch.rand(384,1)*.135
            def low(v):return v*exposure/(1-v+v*exposure)
            q=x[512:896].clone()
            q[:,:3]=low(q[:,:3])
            l=(q[:,:3]*q.new_tensor(r.REC)).sum(-1,keepdim=True)
            q[:,3:6]=(q[:,:3]-l)/(.06+l)
            q[:,24]=1
            q[:,25:]=0
            y=m.film.predict(torch.cat([x,q]))[-1]
            err=(x[:,:3]+y[:1024]-t).abs().mean()
            delta=y[1024:]
            target=(q[:,:3]+delta-low(t[512:896])).abs().mean()
            # Unlit twins of like reflectance require the same answer under unrelated occlusion.
            twin=delta.abs().mean()
            with torch.no_grad():ref=n.film.predict(x)[-1]
            prior=(y[:1024]-ref).abs().mean()
            loss=err+.75*prior+target*.4+penalty*twin
            loss.backward()
            opt.step()
            with torch.no_grad():m.film.a.weight[:,6:].zero_()
            if i in (1,100,400,800,1000):
                trace.append([i]+[float(a.detach()) for a in (err,target,prior,twin)])
        raw=r.encode(m)
        write(root/(name+'.lnr'),raw)
        now=locate(m)
        record(root/(name+'.json'),dict(name=name,seed=391,inputs=meta,steps=1000 if penalty else 0,
            parent=digest(parent.read_bytes()),direct=digest(direct.read_bytes()),sha256=digest(raw),
            penalty=penalty,curve=trace,dev=now))
        print(name,now['x']['peak'],now['x']['residual'],flush=True)
if __name__=='__main__':run()

"""Open development panels. All predictions use the complete frame before masking."""
import sys,json,gzip,os
import numpy as np
import torch
from pnet import WORK,HERE,features,r,load
from pbank import tag,expert
from train import RAY,LIGHT,record
from game.proof import codes,floats
import fit2,scene2,learn32
from benefit import base
from field import stage,probe

def scenes():
    for key,paths in [('ray',scene2.verify('dev',RAY/'dev')),('light',learn32.paths(LIGHT,'dev'))]:
        for p in paths:
            data=fit2.npz(p)
            idx=[2,10,12,17]
            yield key,p.stem,{k:data[k][idx] for k in ('x','t','x0','t0','material','hud','mv')}
    for i in range(8):
        v=stage.sequence('dev',i)
        yield 'field',probe.FAMILIES['dev'][i],{k:v[k][[2,10,12,17]] for k in ('x','t','x0','t0','material','hud','mv')}

def oracle(outputs,t,mask):
    # Linear RGB, clipped endpoints, nonnegative combinations. Shared u across RGB.
    err=abs(outputs-t).mean(-1)
    point=err.min(0)
    n=mask.sum((1,2))
    def frameavg(cost):
        return (cost*mask).sum((-1,-2),dtype='d')/n
    def combine(a):
        return float((a*n).sum()/n.sum())
    def pool(a):
        return float(a[mask].mean(dtype='d'))
    pixel=point.copy()
    frame=frameavg(err).min(0)
    for i in range(9):
        for j in range(9-i):
            y=(i*outputs[0]+j*outputs[1]+(8-i-j)*outputs[2])*.125
            cost=abs(y-t).mean(-1)
            frame=np.minimum(frame,frameavg(cost))
            pixel=np.minimum(pixel,cost)
    return dict(family=min(map(pool,err)),frame=combine(frameavg(err).min(0)),
                frame_grid=combine(frame),pixel=pool(point),pixel_grid=pool(pixel))

def stats(z):
    return dict(mean=float(z.mean()),std=float(z.std()),min=float(z.min()),max=float(z.max()))

def groups(d):
    v=~d['hud']
    motion=np.linalg.norm(d['mv'],axis=-1)>.05
    dark=d['t'].mean(-1)<.12
    m=d['material']
    G=dict(all=v,still=v&~motion,moving=v&motion,shadow=v&dark,
           metal_moving=v&(m==4)&motion,stone_moving=v&(m==5)&motion,
           metal_dark=v&(m==4)&dark,skin_lit=v&(m==1)&((d['t']-d['x']).mean(-1)>.01))
    for k,name in enumerate(('skin','hair','cloth','metal','stone','plant'),1):G[name]=v&(m==k)
    return G

def evaluate(x,t,y,pair,G,stable,gate=None):
    y0=pair
    err=abs(y-t).mean(-1)
    gain=abs(t-x).mean(-1)-err
    b=t-x
    a=y-x
    strong=(b*b).sum(-1)>=.0001
    dot=float((a[strong]*b[strong]).sum())
    vv=float((b[strong]**2).sum())
    aa=float((a[strong]**2).sum())
    return dict(groups={k:dict(n=int(mask.sum()),err=float(err[mask].mean(dtype='d')) if mask.sum()>=64 else None)
                        for k,mask in G.items()},
        beneficial=float((gain>.0001).mean()),harmful=float((gain<-.0001).mean()),
        modified=float((codes(y)!=codes(x)).any(-1).mean()),
        tie=float(abs(y-y0)[stable].mean()) if stable.any() else None,
        gain=dot/vv if vv else None,energy=aa/vv if vv else None,
        cosine=dot/(aa*vv)**.5 if aa*vv else None,gate=gate)

@torch.no_grad()
def run(paths,save,first=False,panels=None):
    torch.set_num_threads(1)
    refs={k:r.load(HERE.parent/'models'/(k+'.lnr')) for k in ('r42','r50','r52')}
    controls={k:base.net(k) for k in ('s32','g32')}
    nets={p.parent.name:load(p) for p in paths}
    info={k:tag(p) for k,p in zip(nets,paths)}
    sets={}
    for domain,name,d in (panels if panels is not None else scenes()):
        x,t=d['x'],d['t']
        G=groups(d)
        stable=(abs(x-d['x0']).max(-1)<1e-6)&(abs(t-d['t0']).max(-1)<1e-6)&~d['hud']
        states={}
        q=r.tensor(np.concatenate([x,d['x0']]))
        f=features(q).permute(0,2,3,1)
        panel={}
        if first:
            teach={k:expert(m,q,f).clip(0,1).numpy() for k,m in refs.items()}
            clean={k:m(q.permute(0,2,3,1).numpy()) for k,m in controls.items()}
            for k,y in dict(teach,**clean,X=q.permute(0,2,3,1).numpy()).items():
                states[k]=evaluate(x,t,*np.split(y,2),G,stable)
            panel=oracle(np.stack([y[:len(t)] for y in teach.values()]),t,G["all"])
        for k,m in nets.items():
            z=m.parts(f)
            raw=f[...,:3]+z['delta']
            y,y0=np.split(raw.clamp(0,1).numpy(),2)
            g=z['gate']
            gate=dict(weight=stats(g),raw=stats(z['raw_gate']),saturated=float(((g==0)|(g==1)).float().mean()),
                      separation=float((z['film']-z['direct']).abs().mean()),free=float(z['free'].abs().mean()),
                      clipped=int(((raw<0)|(raw>1)).sum()))
            states[k]=evaluate(x,t,y,y0,G,stable,gate)
        sets.setdefault(domain,{})[name]=dict(states=states,oracle=panel)
    summary={}
    for domain,families in sets.items():
        for model in next(iter(families.values()))['states']:
            rows={k:v['states'][model] for k,v in families.items()}
            def avg(a):
                vals=[v for v in a if v is not None]
                return float(np.mean(vals)) if vals else None
            values={g:avg(v['groups'][g]['err'] for v in rows.values()) for g in next(iter(rows.values()))['groups']}
            values.update({g:avg(v[g] for v in rows.values()) for g in ('tie','gain','energy','modified')})
            values['worst']=sorted(rows,key=lambda k:-rows[k]['groups']['all']['err'])[:3]
            summary.setdefault(model,{})[domain]=values
    for k,z in summary.items():
        print(k,*(f"{name} {v['all']:.6f} {v['tie']:.6f} {v['metal']:.6f} {v['stone']:.6f}" for name,v in z.items()))
    if save.exists():raise FileExistsError(save)
    base.save(save,dict(source=tag(HERE/'devstudy.py'),models=info,summary=summary,
                        rows=sets,units='linear Rec.709, four open development frames, family mean',uses_target_for_bounds=first))

if __name__=='__main__':
    dest=WORK/(sys.argv[1]+'.json.gz')
    run([WORK/'runs'/k/'model.lnr' for k in sys.argv[2:]],dest,sys.argv[1]=='dev1')

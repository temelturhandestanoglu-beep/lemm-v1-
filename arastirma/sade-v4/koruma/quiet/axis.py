"""Fit an explicitly bounded two-coefficient CPU display model, then lock and verify."""
import slowpan as sp, quiet as q
from pathlib import Path
import numpy as np, sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import model
def fn(ga,gb):
    def f(*a):
        x,A,B,u,s,other,old,trust,age,mv=a
        e=(B-A if s else A-x)-old
        return q.sat(B+u+np.clip(model.pieces(*a)[0]+(ga,gb)[s]*e,-2/255,2/255))
    return f
class C:
    raw=staticmethod(model.raw)
    both=staticmethod(model.both)
def init():
    q.CORE=(q.R>=5)&(q.R<q.H-5)&(q.C>=12)&(q.C<q.W-12)
    q.ADJ=q.CORE[:,1:]&q.CORE[:,:-1]
    q.SEAM=q.ADJ & (q.C[:,1:]%16==0)
def select():
    # Accumulate the full pairwise loss table from six streams, not 36 replays.
    values=np.arange(6)/4
    z=np.zeros((6,6))
    for speed in (.25,.5):
        for op in q.MODELS:
            q.offset=lambda scene,t:sp.ORIGINAL('pan_1',t)*speed
            hist=[None,None]
            total=np.zeros((3,6,6));base=np.zeros(3)
            for t,ref in enumerate(q.trace('pan_sub',op)):
                frame=[];dx=ref[4]
                for ph in q.PHASES:
                    args,hist[ph]=q.observed(ref,t,ph,op,'pan_sub',hist[ph])
                    x,A,B,u,s,other,old=args[:7]
                    e=(B-A if s else A-x)-old
                    d=model.pieces(*args)[0]
                    stream=[B+u]+[q.sat(B+u+np.clip(d+k*e,-2/255,2/255)) for k in values]
                    frame.append(np.array(stream)-ref[-1])
                if t<2: continue
                # Place A-fresh first, B-fresh second. At t-1, order was reversed.
                a,b=frame[::(-1 if t%2 else 1)]
                def pairloss(idx,l,r):
                    l=l[:,q.CORE].reshape(7,-1);r=r[:,q.CORE].reshape(7,-1)
                    base[idx]+=np.sum((l[0]-r[0])**2)
                    total[idx]+=(np.sum(l[1:]**2,axis=1)[:,None]+np.sum(r[1:]**2,axis=1)[None,:]-2*l[1:]@r[1:].T)
                pairloss(2,a,b)
                if t>=3:
                    wa=np.array([q.shift(y,dx) for y in pa]) if dx else pa
                    wb=np.array([q.shift(y,dx) for y in pb]) if dx else pb
                    for idx in ([0,1] if t in (9,10,17,18,25,26) else [0]):
                        pairloss(idx,a,wb);pairloss(idx,wa,b)
                pa,pb=a,b
            z=np.maximum(z,np.sqrt(total/base[:,None,None]).max(0))
    q.offset=sp.ORIGINAL
    ij=np.unravel_index(z.argmin(),z.shape)
    return [float(values[i]) for i in ij],z
orig=q.make
def unseen(scene,t):
    _,tr,age,mv,dx=orig(scene,t);p=q.offset(scene,t)
    h=q.C+p;v=q.R
    edge=.24*np.sin(.16*v)*np.exp(-((h-27-.15*v)/.61)**2)
    x=np.stack((.32+.17*np.sin(.45*h-.38*v)+edge,.49+.24*np.cos(.19*h+.51*v)-edge,.58+.21*np.sin(.63*h-.24*v)+edge),2)
    return q.sat(x),tr,age,mv,dx
def main():
    init();g,z=select()
    print('selected',g,z.min(),flush=True)
    c=C();c.fit=fn(*g);sp.METHODS=('v3','raw','both','fit')
    train=[sp.sweep(speed,op,c) for speed in (.25,.5) for op in q.MODELS]
    rate=max(s['fit'][k]/s['v3'][k] for s in train for k in ('temporal','phase','start_stop'))
    assert abs(rate-z.min())<1e-9
    q.make=unseen
    test={f'{v}/{op}':sp.sweep(v,op,c) for v in (.18,.31,.47,.83) for op in q.MODELS}
    q.make=orig
    probe={k:{op:q.run_pair(k,op,c.fit) for op in q.MODELS} for k in ('fixed','old_A','old_B','flash','confidence','noise','reset')}
    above={k:sum(s['fit'][k]>s['v3'][k]+1e-8 for s in test.values()) for k in ('rgb','phase','temporal','start_stop','color_temporal','edge_X','jump')}
    out=dict(chosen=g,worst_ratio=z.tolist(),test=test,above_v3=above,probe=probe)
    print(above,flush=True)
    Path('axis.json').write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
if __name__=='__main__':main()

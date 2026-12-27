"""Four spatial supports, no renderer. Repeat the locked 2.00 arithmetic bank unchanged."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
PINS={
    'PLAN.md':'2fa092ff1ee4cf369b95a54de1a012a3f75f7c3ab376bc6bd22a2eea70ec398b',
    '../probe.py':'9fe2a564c7e3e032c1632ada732da16010cde133f4b415ef09e474ac3fd36a36',
    '../probe.json':'d876cb2c621a166553d83b74c1c0403391e1c152ffbdf3360c33d8b32598306a',
    '../normpair.json':'86ca4ed48c995ceed7bf7b26cffa6ae4c5c22555c0aa74100e9a9578a4868015',
    '../two.py':'0f378facc3e7de5439530c9ec8f62ee1e67fcc4d71abf4cfd19634fbf9cb1ccc',
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(ok,why):
    if not ok:
        raise ValueError(why)


for key,pin in PINS.items():
    check(sha(HERE/key)==pin,key)
sys.path.insert(0,str(HERE.parent))
import probe as old

F=np.float32
CODE=F(1/255)
AXES=(5,6,7,8)
DIAGONALS=(1,4,2,3)
NAME='cifteksen'
NAMES=(*old.METHODS,NAME,'diagonal')


def peak(v):
    return np.max(np.abs(v),axis=-1)


def gate(v,width):
    t=np.clip((peak(v)-width)/width,F(0),F(1))
    return 1-t*t*(3-2*t)


def combine(p,q,a,b,n):
    mass=p+q
    d=np.divide(p[...,None]*a+q[...,None]*b,mass[...,None],out=np.zeros_like(a),where=mass[...,None]>0)
    support=np.maximum(p,q)-np.minimum(p,q)*(1-gate(a-b,2*CODE))
    return d,support*gate(d,4*CODE+peak(n))


def estimate(x,fresh,own,other,trust,mv,indices=AXES):
    # The candidate indexes only four neighbours in this tensor.
    ix=(0,*indices)
    x=x[:,ix]
    n=old.half(fresh[:,ix])
    t=old.half(np.clip(trust[:,ix],0,1))
    xy=F(16.5)+mv
    ok=(np.isfinite(mv)&(abs(mv)<=64)&(xy>=0)&(xy<32)).all(-1)
    t[:,0]=np.where(ok,t[:,0],F(0))
    valid=t>0
    delta=np.where(valid[...,None],n-own[:,ix],F(0))
    h=np.where(valid[...,None],other[:,ix],F(0))+F(.5)*delta
    r=np.where(valid[...,None],h-n,F(0))
    temporal=t*t*gate(delta,2*CODE)
    reliability=temporal*gate(x-x[:,:1],8*CODE)*gate(n-n[:,:1],4*CODE)
    def axis(i,j):
        weight=np.minimum(reliability[:,i],reliability[:,j])*gate(r[:,i]-r[:,j],2*CODE)
        return weight,F(.5)*(r[:,i]+r[:,j])
    p,a=axis(1,2)
    q,b=axis(3,4)
    d,w=combine(p,q,a,b,n[:,0])
    c=temporal[:,0]*gate(r[:,0],4*CODE+peak(n[:,0]))*(F(.5)*(1-w)+w*gate(r[:,0]-d,2*CODE))
    pred=fresh[:,0]+w[:,None]*d
    out=c[:,None]*h[:,0]+(1-c[:,None])*pred
    check(np.isfinite(out).all() and ((c>=0)&(c<=1)&(w>=0)&(w<=1)).all(),'weights')
    return out,c,w


def local(x,ref,y):
    start=old.codes(x)
    expected=old.codes(ref)-start
    delta=old.codes(y)-start
    return dict(under_half=int((4*old.norm2(delta)<old.norm2(expected)).sum()),
                reversed_effect=int(((delta*expected).sum(-1)<0).sum()),
                new_colour_over1=int(((np.diff(old.opp(expected),axis=2)==0).all(-1)&
                               (peak(np.diff(old.opp(delta),axis=2))>1)).sum()))


def history(c,w):
    return dict(n=int(c.size),high=int((c>.75).sum()),zero=int((c==0).sum()),
                supported=int((w>.75).sum()),minimum=float(c.min()),maximum=float(c.max()),
                mean=float(c.mean(dtype=np.float64)),external_mean=float(w.mean(dtype=np.float64)))


def additional(kind,args,slot,ref,t):
    # The reference and the old bank are kept separate from these diagnostics.
    x,f,o,g,trust,mv=args
    if kind=='shared_corruption' and t<3:
        # Underlying response is static in 'unseen'. Infer the signed corruption
        # from the known clean second phase for this diagnostic only.
        g=g.copy()
        clean_target=ref
        # Original corruption is exactly +/-9 codes before storage. Recover the
        # sign from the fixed generator, not from the clipped display.
        rng=np.random.default_rng(93071)
        rng.integers(-28,29,(old.N//2,1,3))
        rng.integers(-3,4,(old.N,1,3))
        bias=np.where(rng.integers(-16,17,(old.N,9,3))[:,0]>=0,F(9),F(-9))
        g[:,AXES]=old.half(g[:,AXES]+bias[:,None]/F(255))
        return (x,f,o,g,trust,mv),clean_target
    if kind=='legitimate_difference' and t<3:
        # Identical observations, alternative valid target.
        return args,old.compose(x[:,0],f[:,0],g[:,0],slot)
    return args,ref


def trial(case,base,extra=None):
    shape=(2,2,old.T,old.N)
    data={k:np.empty((*shape,3),F) for k in ('ref',*NAMES)}
    weights={k:np.empty((2,*shape),F) for k in (NAME,'diagonal')}
    bank=hashlib.sha256()
    for li,law in enumerate(('axis','opponent')):
        for start in (0,1):
            for t,(args,slot,ref) in enumerate(old.stimuli(case,law,start)):
                if extra:
                    args,ref=additional(extra,args,slot,ref,t)
                for z in (*args,ref):
                    bank.update(np.asarray(z,dtype='<f4').tobytes())
                bank.update(bytes([slot]))
                x,f=args[:2]
                loc=(li,start,t)
                data['ref'][loc]=ref
                for key in NAMES:
                    if key in old.METHODS:
                        g=old.estimate(key,*args)
                    else:
                        g,c,w=estimate(*args,indices=AXES if key==NAME else DIAGONALS)
                        weights[key][(0,*loc)]=c
                        weights[key][(1,*loc)]=w
                    data[key][loc]=old.compose(x[:,0],f[:,0],g,slot)
    rows={}
    if not extra:
        check(bank.hexdigest()==base['input_sha'],'bank '+case)
    for key in NAMES:
        y=data[key]
        r=old.measure(x[:,0],data['ref'],y)
        if not extra and key in old.METHODS:
            check(r==base['results'][key],'control '+case+' '+key)
        rows[key]={**r,**local(x[:,0],data['ref'],y)}
        if key in weights:
            c,w=weights[key]
            rows[key]['first3']=history(c[:,:,:3],w[:,:,:3])
            rows[key]['remaining']=history(c[:,:,3:],w[:,:,3:])
    return dict(input_sha=bank.hexdigest(),results=rows)


def run():
    old_record=json.loads((HERE/'../probe.json').read_text())
    check(set(old.CASES)==set(old_record['cases']),'case set')
    src={**PINS,**{k:sha(HERE/k) for k in ('cifteksen.py','cifteksen.glsl')}}
    return dict(primary=NAME,numpy=np.__version__,strength=2,shape=old_record['shape'],sources=src,
                cases={k:trial(k,old_record['cases'][k]) for k in old.CASES},
                extra={k:trial('unseen',None,k) for k in ('shared_corruption','legitimate_difference')})


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--verify',action='store_true')
    opts=arg.parse_args()
    text=json.dumps(run(),allow_nan=False,sort_keys=True,indent=2)+'\n'
    output=HERE/'cifteksen.json'
    if opts.verify or output.exists():
        check(output.read_text()==text,'replay mismatch')
    else:
        output.write_text(text)
    print(sha(output))

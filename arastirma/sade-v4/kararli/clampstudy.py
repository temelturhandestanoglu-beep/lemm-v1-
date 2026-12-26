"""CPU-only ablation. One-code sensitivity of the extra colour term with fixed x, neighbours and B."""
from pathlib import Path
import json,sys
import predict as p
from images import sub
from candidates import old,m,mix,np
from results import load,D
LIMITS={'soft':None,'bound1':1.,'bound15':1.5,'bound167':1.67}
def corrections(x,nx,sa,sb,n,z,missing=False):
    w=p.smooth(2./255.,3.5/255.,np.min(abs(sa),-1,keepdims=True))
    d=[p.maxabs(x-v) for v in nx]
    t=sum(d)-np.maximum.reduce(d)
    k=p.smooth(.12,.24,(x@p.L)[...,None])
    g=np.maximum(p.smooth(.02/255.,.30/255.,t),p.smooth(12./255.,20./255.,np.ptp(x,axis=-1,keepdims=True)))
    da=(n-sa)*(not missing)
    db=(z-sb)*(not missing)
    chrom=.0975*sa-.21575*sb+.27*da+.13*db
    low=g*(.19*sa+.3095*sb+.105*da+1.12*db+chrom-np.mean(chrom,axis=-1,keepdims=True))
    hot=.1875*sa+.375*sb-.125*da+.875*db
    lift=1.25*sa-.75*sb+.875*da+.25*db
    for name,v in LIMITS.items():
        d=lift-hot if v is None else np.clip(lift-hot,-v/255.,v/255.)
        yield name,p.mix(low,hot+w*d,k),k

def still(src,style):
    x,a,b,_,n3=old.st.read(src,style)
    base=b+old.st.boost(x,a,b)
    sa,n,sb,z=mix.parts(a-x,b-a)
    prior=load('images')[style]
    vals={}
    for phase in ('3','2','1','0'):
        pick=lambda v:sub(v,int(phase))
        scene=pick(x)
        dark=scene@p.L<=.105
        nx=list(map(pick,m.star(x)))
        u,v,w,q=map(pick,[sa,sb,n,z])
        ref,bg=map(pick,[n3,base])
        def calc(aa):
            return {k:p.cap(delta) for k,delta,_ in corrections(scene,nx,aa,v,w,q)}
        center=calc(u)
        change=[calc(p.h(pick(a-x)+sign/255.)) for sign in (-1,1)]
        def rms(e):return float(np.sqrt(np.mean(e**2)))
        rows=vals[phase]={}
        for name,d in center.items():
            e=(np.clip(bg+d,0,1)-ref)*255.
            peak=np.maximum.reduce([np.max(abs(x0[name]-d),axis=-1) for x0 in change])*255.
            row=rows[name]=dict(N3=rms(e),dark=rms(e[dark]),color=rms((e[...,[0,2]]-e[...,1:2])[dark]),
               max=float(peak.max()),over1=int((peak>1.+1e-10).sum()),n=peak.size)
            if name=='soft':
                for key in ('N3','dark','color'):assert abs(row[key]-prior[phase]['soft'][key])<1e-10
            else:assert row['max']<=.1875+(13./27)*LIMITS[name]+1e-10
    return vals

def display(x,a,b,fresh,missing):
    base=p.v3(x,a,b)
    sa,sb=p.h(a),p.h(b)
    out={}
    for name,d,k in corrections(x,p.star(x),sa,sb,p.mean4(sa),p.mean4(sb),missing):
        mix=p.mix(d,.55*fresh,missing*((k*k)*(k*k)))
        out[name]=p.rgb(base+p.cap(mix))[5:-5,5:-5]
    return out
def run(src):
    original=p.display
    try:
        p.display=display
        forecast=p.predict()
    finally:p.display=original
    ref=load('prediction')
    scenes={s:still(src,s) for s in ('standard','natural','cinematic')}
    report={}
    for name in LIMITS:
        hits=[]
        for (net,s,method),metrics in forecast.items():
            if name!=method:continue
            if name=='soft':
                assert metrics==ref['/'.join((net,s,method))]
            for key in ('fall1','flash5_1','flash5_2'):
                hits.append(metrics[key]-ref['/'.join((net,s,'V3'))][key])
        assert len(hits)==18
        scores=[z[name] for style in scenes.values() for z in style.values()]
        prev=load('images')
        baseline=[z['hybrid'] for style in prev.values() for z in style.values()]
        counts={k:sum(t[k]<=b[k]+1e-10 for t,b in zip(scores,baseline,strict=True)) for k in ('N3','dark','color')}
        report[name]=dict(n=sum(v['n'] for v in scores),max=max(v['max'] for v in scores),over1=sum(v['over1'] for v in scores),
                          static=counts,predicted_worse=sum(v>0 for v in hits),worst=max(hits))
        print(name,report[name],flush=True)
    return dict(limits=LIMITS,summary=report,images=scenes,estimates={'/'.join(k):v for k,v in forecast.items()})
if __name__=='__main__':
    out=run(Path(sys.argv[1]))
    (D/'evidence/clamp.json').write_text(json.dumps(out,allow_nan=False)+'\n')

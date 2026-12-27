"""Exact signed finite differences of opponent response with P perturbed and Q held fixed."""
import sys
import numpy as np
import gladeprobe as gp
from gladeprobe import model as m,bank
from nullprobe import quant,opp,delta,v3
from summary import D,sha,write,read

def components(key,x,p,q):
    a,b=p-x,q-p
    u,v=a-m.avg(a),b-m.avg(b)
    s,t=u+v,v-u
    e=lambda f:(f*f).sum(-1,keepdims=True)
    peak=lambda v:abs(v).max(-1,keepdims=True)
    g=1.-(3./255.)/np.maximum(3./255.,np.minimum(peak(a),peak(b)))
    z=e(s)/(e(s)+e(t)+12./255.**2)
    w=(e(a)-e(b))/(e(a)+e(b)+12./255.**2)
    k=(*m.W[key][16:],0.,0.)[:6]
    return s,t,g,z,w,k

def terms(a,b):
    s,t,g,z,w,k=a
    r,u,h,Z,W,K=b
    assert k==K
    np.testing.assert_allclose(s,r,rtol=0.,atol=1.e-14)
    def I(s,t,z,w):
        return (k[0]+k[2]*z+k[4]*w)*s+(k[1]+k[3]*z+k[5]*w)*t
    G=(g+h)*.5
    T=(t+u)*.5
    return ((h-g)*.5*(I(s,t,z,w)+I(r,u,Z,W)),
            G*(k[1]+k[3]*(z+Z)*.5+k[5]*(w+W)*.5)*(u-t),
            G*(Z-z)*(k[2]*s+k[3]*T),G*(W-w)*(k[4]*s+k[5]*T))

LABELS=('gate','opposition','ratio','imbalance','box','half','byte')
def decompose(key,x,p,q,other):
    a,b=[components(key,x,y,q) for y in (p,other)]
    pre=np.stack([opp(v*255.) for v in terms(a,b)],1)
    d,e=[m.centres(x,y,q)[key] for y in (p,other)]
    def levels(d):
        y=q+m.ops['protect'](q,d)
        return opp(255.*d),opp(255.*y),opp(255.*y.astype(np.float16).astype(float)),opp(quant(y)).astype(float)
    s=[u-v for u,v in zip(levels(e),levels(d),strict=True)]
    np.testing.assert_allclose(pre.sum(1),s[0],rtol=0.,atol=1.e-11)
    data=np.concatenate([pre,np.diff(np.stack(s,1),axis=1)],axis=1)
    np.testing.assert_allclose(data.sum(1),s[-1],rtol=0.,atol=1.e-11)
    return data,np.stack(s,1)

def stats(rows,selection):
    data,stages=rows
    out={}
    for k,sel in selection.items():
        u,v=data[sel],stages[sel]
        pred=abs(v).max(-1)>1.+1.e-10
        event=pred[:,-1]
        ch=np.argmax(abs(v[event,-1]),axis=-1)
        action=u[event][np.arange(event.sum()),:,ch]
        value=v[event,-1][np.arange(event.sum()),ch]
        signed=action*np.sign(value[:,None])
        np.testing.assert_allclose(signed.sum(1),abs(value),rtol=0.,atol=1.e-11)
        j=int(abs(value).argmax())
        out[k]=dict(n=len(u),above=pred.sum(0).tolist(),with_event=pred[event].sum(0).tolist(),
                    mean_signed=signed.mean(0).tolist(),mean_abs=abs(signed).mean(0).tolist(),
                    largest=np.bincount(abs(signed).argmax(1),minlength=len(LABELS)).tolist(),
                    peak=dict(move_centre=int(np.flatnonzero(sel)[np.flatnonzero(event)[j]]),channel=int(ch[j]),
                              value=float(value[j]),terms=action[j].tolist()))
    return out

def run():
    p=bank.samples()
    assert bank.digest(p)==bank.PIN
    x,a,b=p[:,:,1,1].astype(float).transpose(1,0,2)/1020.
    base=quant(v3(p/1020.))
    chunks={name:[]for name,_ in m.PAIRS}
    fixed=[]
    for move in bank.MOVES[0]:
        new=p.copy()
        new[:,1:,1,1]+=move
        fixed.append(delta(base,quant(v3(new/1020.)))==0)
        for name in chunks:
            chunks[name].append(decompose(m.SELECT[name],x,a,b,new[:,1,1,1]/1020.))
    dark=np.tile((x@[.25,.5,.25])<=.105,6)
    ok=np.concatenate(fixed)
    masks=dict(all=ok,dark=ok&dark,rest=ok&~dark)
    rows={name:stats(tuple(np.concatenate(v) for v in zip(*a,strict=True)),masks)for name,a in chunks.items()}
    return dict(pins={**gp.sources(),**{k:sha(D/k) for k in ('gladejac.py','test_gladejac.py','nullprobe.py','evidence/gladeprobe.json')}},
                terms=list(LABELS),bank=bank.PIN,rows=rows)

def verify(doc):
    assert doc==run()
    prior=read('gladeprobe')['ordinary']['results']['P']['100']['0']
    for name,rows in doc['rows'].items():
        j=gp.NAMES.index(name)
        for k,r in rows.items():
            t=prior[k]
            assert t['stable']==r['n'] and t['new'][j]==sum(r['largest'])==r['above'][-1]
            assert t['raw_over'][j]==r['above'][1]
            assert t['rounding_required'][j]==r['above'][-1]-r['with_event'][1]
            assert t['rounded_peak'][j]==abs(r['peak']['value'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run() if '--rerun'in sys.argv else read('gladejac')
    verify(doc)
    if '--rerun'in sys.argv:write('gladejac',doc)
    for n,r in doc['rows'].items(): print(n,r['all'])

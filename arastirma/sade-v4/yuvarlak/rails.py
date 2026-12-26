"""One-code saturated RGB sweeps, flat inputs, 3.00. No renderer or training data required."""
import argparse, hashlib, importlib.util, json, sys
from pathlib import Path
import numpy as np
from component import steady
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
METHODS=('layer','guarded','signedfix')

def smooth(a,b,z):
    t=np.clip((z-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)

def v3(p,q):
    # il.comp pair_strength and pair_boost.glsl, settled flat field only.
    # strength_delta = confidence = 1, g_new = 0, p and q preclipped.
    peak=lambda z:np.max(np.abs(z),axis=-1,keepdims=True)
    b=q-p
    d=.5*b*(1.-smooth(.04,.16,peak(b)))
    y=q@np.array([[.2126],[.7152],[.0722]])
    mid=smooth(.015,.095,y)*(1.-smooth(.82,.985,y))
    room=np.where(d>0.,1.-q,q)
    limit=np.where(d!=0.,np.maximum(room-1./2048.,0.)/np.maximum(np.abs(d),1e-6),2.)
    gain=np.minimum(.0195/np.maximum(peak(d),1e-6),.8*np.min(limit,axis=-1,keepdims=True))
    return q+d*mid*np.minimum(1.,gain)

def quant(y):
    # FP16 storage followed by a hypothetical round-to-nearest RGB8 conversion.
    return np.rint(y.astype(np.float16).astype(np.float64)*255.).astype(int)

def rows():
    levels=np.arange(256)
    for i,c in enumerate('RGB'):
        def sweep(u,v):
            return np.roll(np.column_stack((levels,np.full(256,u),np.full(256,v))),i,axis=-1)
        for group,amp,gap in [('steady6',6,0),('steady24',24,0),('unsupported16',16,1)]:
            for k in (-2,0,2):
                yield group,f'{c}{k:+d}',sweep(144,144),np.roll([k,amp,-amp],i),i,gap
        for sign in (-1,1):
            yield 'shadow',f'{c}{sign:+d}',sweep(14,24),np.roll([-2,12,sign*12],i),i,1
    for level in (-32,-18,18,32):
        yield 'grey',f'{level:+d}',np.repeat(levels[:,None],3,axis=-1),np.full(3,level),None,0

def test(pic,x,d,i,gap):
    p=np.clip(x+d,0.,255.)/255.
    x=x/255.
    a=p-x
    q=np.clip(p+(.6*a if gap else d/255.),0.,1.)
    # Each row represents an independent uniform field, not a spatially concatenated image.
    # Same raw increment as the previous observation. No phase/age change.
    out=pic(x,p,q,a,x,slot=0,age=0.,gap=float(gap),past=a,raw_now=a)
    data={name:out[name] for name in METHODS}
    ref,data['channel'],data['aligned'],data['shoulder']=steady(x,p,q,a,x,gap)
    np.testing.assert_allclose(ref,data['guarded'],rtol=0.,atol=1.e-14)
    if not gap:data['v3']=v3(p,q)
    assert np.allclose(np.diff(x[:,0 if i is None else i])*255.,1.)
    if i is not None:
        assert np.all(np.ptp(np.delete(q,i,axis=1),axis=0)==0.)
    results={}
    for name,y in data.items():
        assert np.isfinite(y).all() and y.min()>=0 and y.max()<=1
        z=quant(y); base=quant(q)
        change=z-base
        k=0 if i is None else i
        raw=(y-q)*255.
        interior=(base>0)&(base<255)
        stats=dict(new_rail=int(np.sum(((z==0)|(z==255))&interior)),
            max_gain=float(abs(raw).max()),backsteps=int(np.sum(np.diff(z[:,k])<0)),
            opposite=int(np.sum((a[:,k]*change[:,k]<0)&(abs(a[:,k])>1.e-10))),
            zero_shift=int(np.sum((abs(a[:,k])<1.e-10)&(change[:,k]!=0))))
        if i is not None:
            stationary=np.delete(z,i,axis=1)
            step=np.diff(stationary,axis=0)
            peak=abs(step).max(axis=1)
            layer_step=np.max(abs(np.diff(np.delete(quant(out['layer']),i,axis=1),axis=0)),axis=1)
            j=int(np.argmax(peak))
            stats.update(max_step=int(peak[j]), max_chroma=int(np.max(abs(step[:,0]-step[:,1]))),
                raw_step=float(np.max(abs(np.diff(np.delete(raw,i,axis=1),axis=0)))),
                changed=int(np.sum(peak>0)),over1=int(np.sum(peak>1)),
                new_step=int(np.sum((peak>0)&(layer_step==0))),
                peak_at=j,peak_pair=z[j:j+2].tolist())
            if not gap:
                v3step=abs(np.diff(np.delete(quant(data['v3']),i,axis=1),axis=0)).max(axis=1)
                stats['new_both']=int(np.sum((peak>0)&(layer_step==0)&(v3step==0)))
        else:
            assert np.ptp(z,axis=1).max()==0
        results[name]=stats
    return results,dict(x=255*x,p=255*p,q=255*q,**{name:quant(y) for name,y in data.items()})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,default=HERE/'candidates.py')
    parser.add_argument('--out',type=Path)
    opt=parser.parse_args()
    f=opt.candidate.resolve()
    spec=importlib.util.spec_from_file_location('rail_candidates',f)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    cases={}; examples={}; summary={}
    anchors={'steady24/R-2':[1,2,4,5],'steady6/R-2':[1,2],
        'unsupported16/R-2':[1,2],'steady6/R+0':[0,1],'shadow/R+1':[0,1,6],
        'grey/+32':[187,188,222,223]}
    for group,key,x,d,i,gap in rows():
        name=group+'/'+key
        case,points=test(m.pic,x,d,i,gap)
        cases[name]=case
        if name in anchors:
            examples[name]={k:np.round(v[anchors[name]],6).tolist() for k,v in points.items()}
        for method,stats in case.items():
            dest=summary.setdefault(group,{}).setdefault(method,{'sweeps':0})
            dest['sweeps']+=1
            for k,v in stats.items():
                if k in ('peak_pair','peak_at'):continue
                dest[k]=(max(dest.get(k,0),v) if k.startswith('max_') or k=='raw_step' else dest.get(k,0)+v)
    assert len(cases)==37 and set(examples)==set(anchors)
    obj={'hash':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),f,HERE/'component.py')},
         'sweeps':len(cases),'levels':256,'summary':summary,'examples':examples,'cases':cases}
    if opt.out:
        opt.out.parent.mkdir(parents=True,exist_ok=True)
        opt.out.write_text(json.dumps(obj,separators=(',',':'),allow_nan=False)+'\n')
    print('group method sweeps cross_step chroma_step new_vs_layer new_vs_both new_rail backsteps opposite zero_shift')
    for group,items in summary.items():
        for method,s in items.items():
            print(group,method,*[s.get(k,'-') for k in ('sweeps','max_step','max_chroma','new_step','new_both','new_rail','backsteps','opposite','zero_shift')])

if __name__=='__main__':main()

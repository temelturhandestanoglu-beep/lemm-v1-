"""Replay the three CPU contact tests and intervene at the Shield centre before display."""
from pathlib import Path
import argparse, hashlib, json, os, sys
sys.dont_write_bytecode=True
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
SUITES=('filament','transverse','oblique')
EPS=1.e-10

def geometry(s,q):
    if s=='filament':
        wall=f.panel(q)
        y,x=np.broadcast_arrays(f.Y[None],f.X[:,None])
        return wall,y,x,f.AT,f.T,lambda t:[f.paint(wall,t,c) for c in f.RGB]
    if s=='transverse':
        wall=h.panel(q)
        y,x=np.broadcast_arrays(h.ROW[:,None,None],h.COL)
        return wall,y,x,np.broadcast_to(h.AT[:,None,:],x.shape),h.T,lambda t:[
            h.paint(wall,t,c) for c in (h.RGB[:,0],h.RGB[:,1])]
    wall,lane,y,x,at,_=o.layout(q,f)
    def paint(t):
        mark=np.zeros_like(lane)
        if 4<=t<=16:
            u=f.DY[:,None]*(t-10+np.arange(2))
            mark[o.Y[:,None]+u,o.X[:,None]+f.SIDE[:,None]*u]=True
        assert not mark[y,x].any() and not (mark&~lane).any()
        return [np.where(mark[...,None],c/255.,wall) for c in o.RGB]
    return wall,y,x,at,o.T,paint

def replay(s,op,phase):
    wall,yy,xx,at,length,paint=geometry(s,d.q)
    idx=(yy.ravel(),xx.ravel())
    states=[None]*3
    traces=[]
    for t in range(length):
        frames=[wall,*paint(t)]
        np.testing.assert_allclose(frames[1]@d.q.L,frames[2]@d.q.L,rtol=0,atol=5e-16)
        rows=[]
        for k,img in enumerate(frames):
            arg,states[k]=d.step(img,op,(t+phase)%2,0.,states[k])
            x,p,q,_,slot,other,past,trust,age,mv=arg
            np.testing.assert_array_equal(x[idx],wall[idx])
            assert np.all(age[idx]==0.) and np.all(trust[idx]==1.) and np.all(mv[idx]==0.)
            # Only the comparison stream uses the V3 display. No display is fed back.
            rows.append(np.stack([x[idx],p[idx],q[idx],past[idx],(q+d.q.boost(x,p,q))[idx]],axis=-2))
        traces.append(np.stack(rows,axis=1))
    times=at.ravel()[None,:]+f.AGES[:,None]
    z=np.stack(traces)[times,np.arange(at.size)]
    slot=(times+phase)%2
    return z,slot,at.shape

def outputs(z,slot):
    # T x pixel x stream x RGB. B means the *realised* increment after saturation.
    x,p,q,own,v3=np.moveaxis(z,-2,0)
    assert np.all(x@np.array([.25,.50,.25])<=28/255.)
    # At these dark centres day=0, so Shield's neighbour-dependent multiplier is 1.
    # Do not carry the substituted values into the next frame or recompute the other stage.
    def shield(u,v,hist):
        result=np.empty_like(x)
        for j in (0,1):
            sel=slot==j
            r=x[sel]; a=u[sel]; b=v[sel]
            result[sel]=c.pic(r,a,b,a-r,r,slot=j,past=hist[sel])['shield']
        return result
    def clean(v):
        return np.broadcast_to(v[:,:,:1],v.shape)
    a,b=p-x,q-p
    y=shield(p,q,own)
    fresh=np.where(slot[...,None,None],b,a)
    out=dict(shield=y,A_only=p,B_only=np.clip(x+b,0.,1.),AB=q,
             freeze_display=np.clip(q+clean(y-q),0.,1.),
             own_as_fresh=shield(p,q,fresh))
    # Only change the scalar sent to the existing smoothstep(.5, 2, ...).
    # For mixed signs, no common motion exists across the three channels.
    delta=fresh-own
    common=np.maximum(0.,np.maximum(delta.min(axis=-1,keepdims=True),-delta.max(axis=-1,keepdims=True)))
    median=abs(np.median(delta,axis=-1,keepdims=True))
    out['common']=shield(p,q,fresh-common)
    out['median']=shield(p,q,fresh-median)
    out['shared_mean']=shield(p,q,fresh-delta.mean(axis=-1,keepdims=True))
    np.testing.assert_array_less(common,c.peak(delta)+1.e-15)
    for i in range(1,8):
        u=clean(p) if i&1 else p
        v=np.clip(u+(clean(b) if i&2 else b),0.,1.) if i&3 else q
        key='freeze_'+'+'.join(name for j,name in enumerate(('A','B','own')) if i&(1<<j))
        out[key]=shield(u,v,clean(own) if i&4 else own)
    np.testing.assert_allclose(out['freeze_A+B+own'],clean(y),rtol=0.,atol=1.e-15)
    for z in out.values():
        assert z.min()>=0. and z.max()<=1. and np.isfinite(z).all()
    return dict(V3=v3,**out)

def difference(z,ref):
    if ref=='hue':return z[:,:,1]-z[:,:,2]
    return np.concatenate([z[:,:,1]-z[:,:,0],z[:,:,2]-z[:,:,0]],axis=1)
def step(z,ref):
    r=difference(z,ref)
    return np.diff(r[...,[0,2]]-r[...,1:2],axis=0)
def maximum(z):return np.max(abs(z),axis=-1)
def large(z):return maximum(z)>1.+EPS
def quiet(z):return maximum(z)<EPS
def n(z):return int(np.count_nonzero(z))
def fp16(z):return z.astype(np.float16).astype(np.float64)*255.
def rgb8(z):return np.rint(fp16(z))

def check(s,op,phase,shape,values,record):
    # Check both streams at the original case granularity, before pooling anything.
    ids=np.arange(np.prod(shape)).reshape(8,-1,shape[-1])
    methods=['V3','shield']
    for lane in range(8):
        region='edge' if f.EDGE[lane] else 'inside'
        for pair,idx in enumerate(ids[lane]):
            key=f'normal/{region}/{f.SIDE[lane]}/{f.DY[lane]}/{op}/{phase}'
            if s=='transverse':key+='/'+list(h.PAIRS)[pair]
            for code,fn in [('raw',lambda z:z*255.),('fp16_rgb8',rgb8)]:
                z=fn(np.stack([values[k][:,idx] for k in methods],axis=3))
                for ref in ('hue','empty'):
                    m=f.measures(difference(z,ref).swapaxes(1,2))
                    expected=record['cases'][key][code][ref]
                    for k,v in m.items():
                        np.testing.assert_allclose(v,[expected[k][record['names'].index(a)] for a in methods],
                                                   atol=EPS,rtol=0.,err_msg=f'{s}/{key}/{code}/{ref}/{k}')

def bins(event,key,labels):
    return {str(a):n(event&(key==a)) for a in labels}
def summarize(values,meta,ref):
    def align(z):
        return z if ref=='hue' else np.concatenate([z,z],axis=1)
    v=values['V3']; y=values['shield']
    q8=quiet(step(rgb8(v),ref))
    raw=step(y*255.,ref); half=step(fp16(y),ref); direct=step(np.rint(y*255.),ref)
    rounded=step(rgb8(y),ref)
    event=q8 & large(rounded)
    controls={}
    for k,z in values.items():
        if k=='V3':continue
        r=step(z*255.,ref); t=step(rgb8(z),ref)
        e=q8&large(t)
        controls[k]=dict(retained=n(e&event),removed=n(~e&event),introduced=n(e&~event),total=n(e),
                         raw_over1_at_original=n(large(r)&event),raw_peak_at_original=float(maximum(r)[event].max(initial=0.)),
                         raw_peak_all=float(maximum(r).max()),rgb8_peak_all=float(maximum(t).max()))
    controls['direct_rgb8_fixed_quiet']=dict(retained=n(event&large(direct)),introduced=n(~event&q8&large(direct)))
    terms={'A':step(values['A_only']*255.,ref),'AB':step(values['AB']*255.,ref)}
    terms['B']=terms['AB']-terms['A']
    terms['display']=raw-terms['AB']
    slow=step(values['own_as_fresh']*255.,ref)
    terms['display_no_change']=slow-terms['AB']
    terms['display_change']=raw-slow
    terms['fp16']=half-raw
    terms['rgb8']=rounded-half
    np.testing.assert_allclose(sum(terms[k] for k in ('A','B','display','fp16','rgb8')),rounded,atol=EPS,rtol=0.)
    # For each crossing pick the larger rounded opponent component (ties go to R-G).
    # Project the additive decomposition onto its sign; negative terms oppose that step.
    i=abs(rounded).argmax(axis=-1,keepdims=True)
    def selected(z):return np.take_along_axis(z,i,axis=-1)[...,0][event]
    def projection(z):
        a=selected(z)*np.sign(selected(rounded))
        return dict(mean=float(a.mean()) if len(a) else None,peak_abs=float(abs(a).max(initial=0.)),
                    supports=n(a>EPS),opposes=n(a<-EPS))
    by={k:bins(event,align(z),np.unique(z)) for k,z in meta.items()}
    # Temporal difference of the part attributable to Shield's change signal.
    g=difference((y-values['own_as_fresh'])*255.,ref)
    signal=maximum(g[...,[0,2]]-g[...,1:2])
    timeline={}
    for phase in ('A','B'):
        sel=event&(align(meta['arriving'])==phase)
        row=timeline[phase]={'count':n(sel)}
        for when,mag in [('previous',signal[:-1]),('current',signal[1:])]:
            x=mag[sel]
            row[when]=dict(zero=n(x<EPS),over1=n(x>1.+EPS),median=float(np.median(x)),peak=float(x.max()))
    for k in ('shield','AB','freeze_display','own_as_fresh','common','median','shared_mean'):
        response=step(rgb8(values[k]),ref)
        mask=large(response)&q8
        controls[k].update(by_phase=bins(mask,align(meta['arriving']),('A','B')),
                           by_suite=bins(mask,align(meta['suite']),SUITES),
                           by_age=bins(mask,align(meta['age']),f.AGES[1:]))
    status={'raw_already_over1' :large(raw),'half_over1':large(half),
            'raw_quiet_v3':quiet(step(v*255.,ref)),'direct_rgb8_over1':large(direct),
            'AB_over1':large(step(rgb8(values['AB']),ref))}
    status['raw_and_direct_under_or_equal1']=~large(raw)&~large(direct)
    status['raw_and_half_under_or_equal1']=~large(raw)&~large(half)
    return dict(change_signal=timeline,transitions=event.size,v3_quiet=n(q8),new_over1=n(event),by=by,
                at_original={k:n(event&mask) for k,mask in status.items()},
                signed_projection={k:projection(z) for k,z in dict(**terms,raw=raw,displayed=rounded).items()},
                controls=controls)

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--candidate',type=Path,default=HERE.parent/'eksen/axis.py')
    p.add_argument('--out',type=Path,default=Path('evidence/stage.json'))
    a=p.parse_args()
    root=a.root.resolve()
    sys.path[:0]=[str(root/'omuz'),str(root/'eksen')]
    global f,h,o,c,d
    import filament as f,transverse as h,oblique as o
    d=f.load(root/'bagimsiz/directional.py')
    d.q=d.load(root/'koruma/quiet/quiet.py','stage_quiet')
    c=f.load(a.candidate.resolve())
    files=[Path(__file__),a.candidate,root/'omuz/candidates.py',root/'koruma/quiet/quiet.py',
           root/'bagimsiz/directional.py',root/'omuz/filament.py',root/'omuz/transverse.py',root/'eksen/oblique.py']
    files.extend(root/'eksen/evidence'/f'{k}.json' for k in ('joint','fit',*SUITES))
    result={'scope':'CPU Shield 3.00, synthetic contacts, no feedback from display',
            'sha256':{k.name:hashlib.sha256(k.read_bytes()).hexdigest() for k in files}}
    batches=[]; keys=[]; checked=0
    for s in SUITES:
        record=json.loads((root/'eksen/evidence'/f'{s}.json').read_text())
        assert not record['smoke']
        for op in d.q.MODELS:
            for phase in (0,1):
                z,slot,shape=replay(s,op,phase)
                v=outputs(z,slot)
                check(s,op,phase,shape,v,record)
                checked+=8*(4 if s=='transverse' else 1)
                edge=np.repeat(f.EDGE,slot.shape[1]//8)
                keys.append(dict(suite=s,model=op,region=np.where(edge,'edge','inside'),phase=phase,
                                 arriving=np.where(slot[1:],'B','A'),age=f.AGES[1:,None],
                                 contact=np.where(f.AGES[1:,None]>(0 if s=='transverse' else 1),'after',
                                    np.where(f.AGES[1:,None]<(0 if s=='transverse' else -1),'before','during'))))
                batches.append(v)
    result['normal_cases_verified']=checked
    values={k:np.concatenate([v[k] for v in batches],axis=1) for k in batches[0]}
    meta={k:np.concatenate([np.broadcast_to(t[k],t['arriving'].shape) for t in keys],axis=1) for k in keys[0]}
    for ref,total in [('hue',196),('empty',260)]:
        result[ref]=summarize(values,meta,ref)
        assert result[ref]['new_over1']==total
        print(ref,result[ref]['by'],result[ref]['at_original'],flush=True)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()

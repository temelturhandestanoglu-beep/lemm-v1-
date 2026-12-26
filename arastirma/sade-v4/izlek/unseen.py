"""Independent dark contacts at 3.00. Fixed CPU test bank, never a fitting set."""
from pathlib import Path
from types import SimpleNamespace
import argparse, hashlib, json, os, sys
sys.dont_write_bytecode=True
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
SEED=245936
TONES=(7,12,17,22)
TEXTURES=('grain','wave','tile')
SUITES=('filament','transverse','oblique')
EPS=1.e-10
LINT=np.array([2126,7152,722])

def design():
    # Integer null vectors give *exactly* matched Rec.709 weighted luminances.
    rng=np.random.default_rng(SEED)
    ds=np.array([(r,g,-(2126*r+7152*g)//722) for r in range(1,253) for g in range(-100,101)
                 if (2126*r+7152*g)%722==0 and abs((2126*r+7152*g)//722)<=250])
    assert (ds@LINT==0).all()
    seen=set()
    def pair(lo,hi):
        for _ in range(10000):
            diff=ds[rng.integers(len(ds))]
            base=rng.integers(1,256-abs(diff))
            rgb=np.stack([base+np.maximum(0,diff),base-np.minimum(0,diff)])
            key=tuple(rgb.ravel())
            if key not in seen and lo<=(rgb[0]@LINT)/10000<hi:
                seen.add(key)
                return rgb.tolist()
        raise ValueError('luminance band')
    bank=[]
    for j,texture in enumerate(TEXTURES):
        for i,tone in enumerate(TONES):
            bank.append(dict(tone=tone,texture=texture,edge=(9,24,58,105)[(i+j)%4],
                             tint=[[-3,1,4],[5,-2,-3],[-1,3,-6],[1,0,-1]][(i-j)%4],
                             noise=int(rng.integers(2**32)),colours={
                'filament':[pair(18,145)],'oblique':[pair(23,157)],
                'transverse':[pair(15,37),pair(37,73),pair(73,123),pair(123,210)]}))
    return bank

def panel(s,q,plan):
    # Texture is defined in shared local coordinates, independent of side/edge.
    if s=='filament':
        lane=np.clip((q.C-4)//10,0,7)
        u=(q.C-f.X[lane])*f.SIDE[lane];v=q.R
        light=f.EDGE[lane]&(u>0)
    elif s=='transverse':
        lane=np.argmin(abs(q.R[...,None]-h.ROW),axis=-1)
        u=(q.R-h.ROW[lane])*f.SIDE[lane];v=(q.C-1)%21-10
        light=f.EDGE[lane]&(u>0)
    else:
        lane=(q.R//23)*4+q.C//22
        u=(q.C-o.X[lane])*f.SIDE[lane];v=q.R-o.Y[lane]
        light=f.EDGE[lane]&(u<=v)
    rng=np.random.default_rng(plan['noise']+SUITES.index(s))
    a,b=rng.uniform(-np.pi,np.pi,2)
    grain=rng.normal(size=(64,64))[u%64,v%64]
    t={'grain':2.45*grain,'wave':3.2*np.sin(1.35*u+.63*v+a)+1.2*np.cos(1.1*v+b),
       'tile':3.8*(-1.)**((u//2+v//3)%2)+.8*grain}[plan['texture']]
    light_delta=np.array([.83,1.,1.15])*plan['edge']
    rgb=(plan['tone']+t)[...,None]+plan['tint']
    return np.rint(np.clip(rgb,1.,27.)+light[...,None]*light_delta)/255.

def geometry(s,plan):
    wall,yy,xx,at,T,old=stage.geometry(s,q)
    if s=='filament':
        lane=np.isin(q.C,f.X+f.SIDE); oldrgb=f.RGB[None]
    elif s=='transverse':
        lane=np.isin(q.R,h.TRACK); oldrgb=h.RGB
    else:
        lane=o.layout(q,f)[1];oldrgb=o.RGB[None]
    if plan is not None:
        wall=panel(s,q,plan)
    rgb=oldrgb if plan is None else np.array(plan['colours'][s])
    np.testing.assert_array_equal(rgb[:,0]@LINT,rgb[:,1]@LINT)
    assert not lane[yy,xx].any() and (wall[yy,xx]@[.25,.50,.25]<=28/255.).all()
    def paint(t):
        if s=='filament':return [f.paint(wall,t,c) for c in rgb[0]]
        if s=='transverse':return [h.paint(wall,t,c) for c in (rgb[:,0],rgb[:,1])]
        mark=np.zeros_like(lane)
        if 4<=t<=16:
            u=f.DY[:,None]*(t-10+np.arange(2))
            mark[o.Y[:,None]+u,o.X[:,None]+f.SIDE[:,None]*u]=True
        return [np.where(mark[...,None],c/255.,wall) for c in rgb[0]]
    if plan is None:
        for t in range(T):np.testing.assert_array_equal(paint(t),old(t))
    # Four diagonal samples at (+/-4,+/-4), each with two passes of radius one.
    # Preserve every offset through six. In the horizontal test the outer
    # samples touch rows 0 and H-1. Reflect *including* the edge there so both
    # one-pass stencils see the same edge replication as the unstacked images.
    coords=lambda a:np.unique(a.ravel()[:,None]+np.arange(-6,7))
    rows,cols=coords(yy),coords(xx)
    assert yy.min()>=4 and xx.min()>=4 and yy.max()<q.H-4 and xx.max()<q.W-4
    iy,ix=np.searchsorted(rows,yy.ravel()),np.searchsorted(cols,xx.ravel())
    def mirror(v,n):
        return np.where(v<0,-v-1,np.where(v>=n,2*n-v-1,v))
    sub=np.ix_(mirror(rows,q.H),mirror(cols,q.W))
    movies=[]
    for t in range(T):
        hot,cold=paint(t)
        np.testing.assert_allclose(hot@q.L,cold@q.L,rtol=0.,atol=6e-16)
        for z in (hot,cold):assert not np.any(z[~lane]!=wall[~lane])
        movies.append(np.stack([wall[sub],hot[sub],cold[sub]]))
    return np.stack(movies),lane[sub],iy,ix,at

def inputs(scenes):
    movies,lane,iy,ix,at=scenes[0]
    T,streams,H,W,_=movies.shape
    count=len(scenes)
    # Each centre has a six-pixel margin, even at the boundaries of stacked images.
    frames=np.stack([k[0] for k in scenes],axis=1).reshape(T,-1,W,3)
    idx=(iy[:,None,None]+H*np.arange(count*streams).reshape(count,streams),ix[:,None,None])
    y,x=idx
    clean=(y[:,:,:1],x)
    times=f.AGES[:,None]+at.ravel()
    d.q=SimpleNamespace(C=np.empty(frames.shape[1:3]),sat=q.sat,model=q.model)
    return frames,idx,clean,times,lane

def replay(data,op,phase):
    frames,idx,clean,times,lane=data
    y,x=idx
    H,W=lane.shape
    states=None
    shifts=np.array([[1,0],[-1,0],[0,1],[0,-1]])
    ri=y[...,None]+shifts[:,0];ci=x[...,None]+shifts[:,1]
    track=lane[ri%H,ci][...,None]
    dy=np.array([-4,4,-4,4]);dx=np.array([-4,-4,4,4])
    ry=y[...,None]+dy;cx=x[...,None]+dx
    diag_track=lane[ry%H,cx][...,None]
    # Distance-three control: no stroke is inside the two-pass V3 support.
    far=np.ones_like(lane)
    for dr in range(-2,3):
        for dc in range(-2,3):
            if abs(dr)+abs(dc)<=2:far&=~np.roll(lane,(dr,dc),(0,1))
    far[:2]=False;far[-2:]=False
    assert far.any() and times.min()>=0 and times.max()<len(frames)
    sampled=None
    # Use the original recurrence. Never read a display value into the state.
    for t,img in enumerate(frames):
        args,states=d.step(img,op,(t+phase)%2,0.,states)
        img,p,b,_,slot,other,own,trust,age,mv=args
        assert (trust[idx]==1.).all() and (age[idx]==0.).all() and (mv[idx]==0.).all()
        assert (img[idx]==img[clean]).all()
        # V3 uses only centre stages and its own input neighbourhood.
        display=b+q.boost(img,p,b)
        v3=display[idx]
        control=display.reshape(-1,3,H,W,3)[:,:,far]
        assert (control==control[:,:1]).all()
        # Isolated: restore centre/history from the blank pass, preserving the track.
        blank=lambda z:np.broadcast_to(z.reshape(-1,3,H,W,3)[:,:1],z.reshape(-1,3,H,W,3).shape).reshape(z.shape)
        pb,bb=blank(p),blank(b)
        iso=bb[idx]+q.boost(img,pb,bb)[idx]
        v=np.stack([v3,iso],axis=-2)
        sel,j=np.where(times==t)
        if not len(j):continue
        # Eight lanes and up to four colour pairs. Sample only requested windows.
        neigh=img[ri[j],ci[j]]
        centre=img[idx][j]
        n=other[ri[j],ci[j]] if slot else p[ri[j],ci[j]]-neigh
        n=np.stack([n.mean(axis=-2),np.where(track[j],n,n[:,:,:1]).mean(axis=-2)],axis=-2)
        m=np.broadcast_to(neigh.mean(axis=-2)[...,None,:],n.shape)
        second=np.partition(abs(neigh@q.L-(centre@q.L)[...,None]),1,axis=-1)[...,1:2]
        second=np.broadcast_to(second[...,None,:],n.shape[:-1]+(1,))
        def both(z):
            raw=z[idx][j]
            return np.stack([raw,np.broadcast_to(raw[:,:,:1],raw.shape)],axis=-2)
        diagonal=(ry[j],cx[j])
        fresh=b[diagonal]-p[diagonal] if slot else p[diagonal]-img[diagonal]
        delta=fresh-own[diagonal]
        isolated=np.where(diag_track[j],delta,delta[:,:,:1])
        field=np.stack([delta.mean(axis=-2),isolated.mean(axis=-2)],axis=-2)
        z=np.concatenate([both(img),both(p),both(b),both(own),n,m,second,field,v[j]],axis=-1)
        if sampled is None:sampled=np.full((*times.shape,*z.shape[1:]),np.nan)
        sampled[sel,j]=z
    assert np.isfinite(sampled).all()
    # first/last frames in each natural V3 window must match unpainted.
    ends=sampled[[0,-1],...,0,-3:]
    np.testing.assert_allclose(ends,np.broadcast_to(ends[:,:,:,:1],ends.shape),atol=EPS,rtol=0.)
    return sampled,(times+phase)%2

def apply(z,slot):
    result=None
    for j in (0,1):
        pick=slot==j
        w=z[pick]
        xy=w.shape
        x,p,b,own,n,m,second,field,v3=np.split(w.reshape(-1,3,2,25),[3,6,9,12,15,18,19,22],axis=-1)
        # trust=1, age=0 and motion=0 asserted in replay().
        assert field.shape==x.shape
        out=c.pic(x,p,b,n,m,slot=j,past=own,age=0.,gap=0.,mv=np.zeros((*x.shape[:-1],2)),
                  second=second,field=field)
        names=['V3',*out]
        assert len(names)==len(set(names))
        if result is None:
            result=np.empty((*z.shape[:-1],len(names),3))
            methods=names
        assert methods==names
        result[pick]=np.stack([v3,*out.values()],axis=-2).reshape(*xy[:-1],len(names),3)
    assert np.isfinite(result).all() and result.min()>=-EPS and result.max()<=1.+EPS
    np.testing.assert_allclose(result[:,:,:,1,1,0],result[:,:,:,2,1,0],atol=EPS,rtol=0.)
    return result*255.,methods

def amplitude(z):
    return abs(np.diff(z[...,[0,2]]-z[...,1:2],axis=0)).max(axis=-1)

def metrics(z,raw):
    # ages, cases, probes, mode, method, channels
    colour=z[...,[0,2]]-z[...,1:2]
    steps=np.diff(colour,axis=0)
    strength=abs(steps).max(axis=-1)
    quiet=strength[...,:1]<EPS
    new=np.where(quiet&(strength>1.+EPS),strength,0.)
    axes=(0,2)
    checks={}
    if raw is not None:
        before,direct=raw
        checks=dict(raw_over1_here=((new>0.)&(before>1.+EPS)).sum(axis=axes),
                    raw_quiet_here=((new>0.)&(before[...,:1]<EPS)).sum(axis=axes),
                    direct_rgb8_over1_here=((new>0.)&(direct>1.+EPS)).sum(axis=axes))
    rms=lambda a:np.sqrt(np.mean(a*a,axis=(0,2,5)))
    return dict(**checks,step=rms(steps),peak_step=strength.max(axis=axes),
                new_over1=(new>0.).sum(axis=axes),peak_new=new.max(axis=axes),
                excess=np.maximum(0.,new-1.).sum(axis=axes),over1=(strength>1.+EPS).sum(axis=axes),
                rgb=rms(z),colour=rms(colour),tail=rms(colour[(f.AGES>=3)&(f.AGES<=6)]),
                last=abs(colour[-1]).max(axis=(1,4)))

def measure(z,shape):
    # Split the colour pairs before combining empty comparisons.
    t,points,n,_,_,m,_=z.shape
    rows=z.transpose(0,2,1,3,4,5,6).reshape(t,-1,shape[-1],3,2,m,3)
    result={}
    def contrast(arr,ref):
        blank,hot,cold=np.moveaxis(arr,3,0)
        return hot-cold if ref=='hue' else np.concatenate([hot-blank,cold-blank],axis=2)
    direct=np.rint(rows); rounded=f.rounded(rows)
    for ref in ('hue','empty'):
        raw=contrast(rows,ref)
        result['raw/'+ref]=metrics(raw,None)
        checks=amplitude(raw),amplitude(contrast(direct,ref))
        result['fp16_rgb8/'+ref]=metrics(contrast(rounded,ref),checks)
    return result

def casekeys(s,op,phase):
    for i in range(8):
        region='edge' if f.EDGE[i] else 'inside'
        key=f'{region}/{f.SIDE[i]}/{f.DY[i]}/{op}/{phase}'
        if s=='transverse':
            for j,a in enumerate(h.PAIRS):yield key+'/'+a
        else:yield key

def verify(record,keys,measures,names):
    known=[k for k in record['names'] if k in names]
    assert 'V3' in known and 'shield' in known
    indices=[names.index(k) for k in known]
    original=[record['names'].index(k) for k in known]
    for test,row in measures.items():
        code,ref=test.split('/')
        cases=[[record['cases'][u+'/'+k][code][ref] for u in f.MODE] for k in keys]
        for metric in cases[0][0]:
            expected=np.array([[v[metric] for v in a] for a in cases])
            np.testing.assert_allclose(row[metric][...,indices],expected[...,original],atol=EPS,rtol=0.,
                                       err_msg=test+'/'+metric)
    return known

def summarize(data,idx,mode,tags,full=False):
    out={'cases':int(idx.sum())}
    for test,group in data.items():
        def values(k):return group[k][idx,mode]
        step=values('step')
        peak=values('peak_step')
        count=values('new_over1')
        worst=values('peak_new')
        gap=step-step[:,:1]
        row=out[test]=dict(new_over1=count.sum(0).tolist(),peak_new=worst.max(0).tolist(),
                           cases_new=(count>0).sum(0).tolist(),step_worse=(gap>EPS).sum(0).tolist(),
                           peak_step_worse=(peak>peak[:,:1]+EPS).sum(0).tolist())
        if full:
            if test.startswith('fp16_rgb8'):
                for k in ('raw_over1_here','raw_quiet_here','direct_rgb8_over1_here'):
                    row[k]=values(k).sum(0).tolist()
            row.update(step=step.mean(0).tolist(),peak_step=peak.max(0).tolist(),
                       excess=values('excess').sum(0).tolist(),
                       max_step_delta=gap.max(0).tolist(),
                       worst_step=tags[idx][gap.argmax(0)].tolist(),
                       worst_new=[str(t) if w else None for t,w in zip(tags[idx][worst.argmax(0)],worst.max(0))])
    return out

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--candidate',type=Path,default=HERE/'axis.py')
    p.add_argument('--out',type=Path,default=Path('evidence/unseen.json'))
    a=p.parse_args()
    root=a.root.resolve()
    sys.path[:0]=[str(root/'omuz'),str(root/'eksen'),str(root/'izlek')]
    global stage,f,h,o,c,d,q
    import stage,filament as f,transverse as h,oblique as o
    stage.f=f;stage.h=h;stage.o=o
    d=f.load(root/'bagimsiz/directional.py')
    q=d.load(root/'koruma/quiet/quiet.py','unseen_quiet')
    bank=design()
    files=[Path(__file__),a.candidate,root/'omuz/candidates.py',root/'koruma/quiet/quiet.py',
           root/'bagimsiz/directional.py',root/'omuz/filament.py',root/'omuz/transverse.py',
           root/'eksen/oblique.py',root/'izlek/stage.py']
    files.extend(root/'izlek/evidence'/f'{k}.json' for k in SUITES)
    fit=a.candidate.resolve().parent/'evidence/solve.json'
    if fit.exists():files.append(fit)
    result={'scope':'3.00 synthetic CPU contacts; held out of calibration','seed':SEED,'bank':bank,
            'sha256':{k.name:hashlib.sha256(k.read_bytes()).hexdigest() for k in files}}
    c=f.load(a.candidate.resolve())
    result['field']={'offsets':[[-4,-4],[4,-4],[-4,4],[4,4]],'radius':6}
    tags=[]; results=[]; names=None; checked=0; verified={}
    for s in SUITES:
        record=json.loads((root/'izlek/evidence'/f'{s}.json').read_text())
        assert not record['smoke']
        for start in (-1,*range(0,len(bank),3)):
            plans=[None] if start<0 else bank[start:start+3]
            scenes=[geometry(s,k) for k in plans]
            data=inputs(scenes)
            for op in q.MODELS:
                for phase in (0,1):
                    z,labels=apply(*replay(data,op,phase))
                    if names is None:names=labels
                    assert labels==names
                    measures=measure(z,scenes[0][-1].shape)
                    keys=list(casekeys(s,op,phase))
                    if start<0:
                        verified[s]=verify(record,keys,measures,names)
                        checked+=len(keys)
                    else:
                        results.append(measures)
                        if s=='transverse':
                            keys=[k.rsplit('/',1)[0]+f'/pair{j%4}' for j,k in enumerate(keys)]
                        tags.extend([f'{start+i:02d}/{s}/{k}' for i in range(len(plans)) for k in keys])
        print('checked',s,flush=True)
    assert checked==192 and len(tags)==192*len(bank) and len(set(tags))==len(tags)
    known=[n for n in names if all(n in v for v in verified.values())]
    result.update(names=names,original_verified_per_mode=checked,original_methods_checked=known,
                  transitions_per_mode={'hue':18432*len(bank),'empty':36864*len(bank)})
    metrics_by_case={u:{v:np.concatenate([a[u][v] for a in results]) for v in results[0][u]} for u in results[0]}
    bank_id,suites,regions=np.array([k.split('/')[:3] for k in tags]).T
    tags=np.array(tags)
    for mode,m in enumerate(f.MODE):
        report=result[m]=summarize(metrics_by_case,np.ones(len(tags),dtype=bool),mode,tags,True)
        report['by_suite']={s+'/'+region:summarize(metrics_by_case,(suites==s)&(regions==region),mode,tags,True)
                           for s in SUITES for region in ('inside','edge')}
        report['by_bank']={k:summarize(metrics_by_case,bank_id==k,mode,tags) for k in np.unique(bank_id)}
        for ref in ('hue','empty'):
            z=report['fp16_rgb8/'+ref]
            print(m,ref,dict(zip(names,zip(z['new_over1'],z['peak_new'],z['step_worse']))),flush=True)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')

if __name__=='__main__':main()

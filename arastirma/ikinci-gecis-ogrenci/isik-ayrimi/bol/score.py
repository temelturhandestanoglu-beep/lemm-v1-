"""Independent labels. Mean per pixel inside a scene, same weight per scene and per phase."""
import numpy as np, cv2, sys, json, time
from pathlib import Path
from alternating.scenes import shift,warp,scene,PAIRED
from baselines import extrapolate
cv2.setNumThreads(1)
tags=['Ortak','Sade','Bolgesel']
def lab(a):return cv2.cvtColor(cv2.blur(np.clip(a,0,1).astype('f'),(3,3)),cv2.COLOR_RGB2LAB)
def avg(a):return float(np.mean(a,dtype='f8'))
def ref(k,empty=False):
    if not empty or k in PAIRED:
        path='paired' if empty else 'test'
        with np.load(f'local/{path}/{k}.npz') as z:return z['r1'],z['r2']
    with np.load(f'cache/ref_paired_{k}.npz') as z:return z['1009'],z['2027']
def scorefull(c,out,rr):
    d=[]
    for v in rr:
        e=(out[:10]-v)*255
        flick=[]
        for t in range(3,10):
            p=warp(e[t-1],c,t,t-1)
            z=warp(warp(e[t-2],c,t-1,t-2),c,t,t-1)
            flick.append((e[t]-2*p+z)*.25)
        l=(e[3:]@np.array([.2126,.7152,.0722],'f'))[...,None]
        d.append([e[3:],np.stack(flick),e[3:]-l])
    return {n:avg(x*y) for n,x,y in zip(('err','flick','chroma'),*d)}
def masks(c):
    fg,path=c['fg'],c['path'][:,0]
    def world(a,t):return shift(a,*-path[t])
    back=~np.stack([world(m,t) for t,m in enumerate(fg)])
    never=back.all(axis=0)
    ages=np.zeros(never.shape,'u1');axis=np.zeros((*never.shape,3),'f')
    cells=[]
    for t in range(3,10):
        new=~back[t-1]&back[t]
        assert np.array_equal(new,world(c['exposed'][t],t))
        ages=np.where(new,1,np.where((ages>0)&back[t],ages+1,0))
        v=world(lab(c['x'][t-1]),t-1)-world(lab(c['x'][t]),t)
        axis[new]=v[new]/np.maximum(np.linalg.norm(v[new],axis=-1,keepdims=True),1e-6)
        moved=shift(ages,*path[t]);direction=shift(axis,*path[t])
        di=np.rint(cv2.distanceTransform((~fg[t]).astype('u1'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)).astype('i')
        control=shift(never,*path[t]);h=np.bincount(di[control],minlength=512)
        inds=(moved>0)&(h[di]>0)
        assert not np.any(inds&control)
        cells.append((t,inds,control,di,h,moved[inds],direction[inds],int((moved>0).sum())))
    return cells
def paired(cells,a,b):
    cols=[]
    for t,idx,control,di,h,age,direction,total in cells:
        delta=lab(a[t])-lab(b[t]);de=np.linalg.norm(delta,axis=-1)
        area=(de>=2.3)*100.;strength=np.maximum(de-1,0)
        def backproj(s):
            return (np.bincount(di[control],weights=s[control],minlength=512)/np.maximum(h,1))[di[idx]]
        towards=(np.sum(delta[idx]*direction,axis=1)>=2.3)*100.
        cols.append(np.stack([age,age*0+t,area[idx],backproj(area),strength[idx],backproj(strength),towards]))
    arr=np.concatenate(cols,axis=1)
    def f(x):
        assert x.shape[1]
        a,b,c,d,e=x[2:].mean(1)
        return dict(n=x.shape[1],opened=a,control=b,excess=a-b,power=c,cpower=d,intensity=c-d,toward=e)
    return dict(all=f(arr),ages=[f(arr[:,arr[0]==j]) for j in range(1,8)],slots=[f(arr[:,arr[1]%2==j]) for j in (0,1)])
def fixed(c,arr,maturity):
    path=c['path'][:,0]
    def shift3(a,t):return shift(a,*(path[3]-path[min(9,t)]))
    same=c['exposed'][3].copy()
    for t in range(3,10):
        same&=~shift3(c['fg'][t],t)
        same&=np.all(shift3(c['x'][t],t)==c['x'][3],axis=2)
    seq=np.stack([shift3(maturity[t],t)[same] for t in range(3,13)])
    rgb=np.stack([np.stack([shift3(v[t],t)[same] for t in range(3,13)]) for v in arr])
    step=np.diff(rgb,axis=1)*255
    stats=[]
    for j in (7,8):
        mask=(seq[:-1]==j)&(seq[1:]==j+1)
        p=step[:,mask]
        q=[np.abs(p[1]),np.abs(p[2]),np.abs(p[2]-p[1])]
        stats.append(dict(n=int(mask.sum()),sums=[float(a.sum(dtype='f8')/3) for a in q],p95=[float(np.percentile(a.mean(-1),95)) if a.size else None for a in q]))
    return same,stats
def twin(c,o,z,same):
    axis=shift(lab(c['x'][2]),*(c['path'][3,0]-c['path'][2,0]))-lab(c['x'][3])
    axis=axis[same];axis/=np.maximum(np.linalg.norm(axis,axis=-1,keepdims=True),1e-6)
    ans=[]
    for t in range(3,10):
        d=shift(lab(o[t])-lab(z[t]),*(c['path'][3,0]-c['path'][t,0]))[same]
        norm=np.linalg.norm(d,axis=1)
        ans.append(dict(n=int(same.sum()),area=100*avg(norm>=2.3),toward=100*avg((axis*d).sum(1)>=2.3),power=avg(np.maximum(norm-1,0))))
    return ans
def score(k,base):
    c,empty=[scene(k,repo=Path('.'),empty=v) for v in [False,True]]
    cells=masks(c);r,er=ref(k),ref(k,True)
    d={};m={};audit={}
    for name in ['obj','empty','twin']:
        p=base/f'{name}{k}.npz'
        if not p.exists():continue
        with np.load(p) as z:
            d[name]=z['frames'].astype('f')
            m[name]=z['ages']
            if 'off' in z:audit[name]=dict(off=int(z['off'].sum()),offdiff=int(z['offdiff'].sum()),checks=int(z['hashes'].size))
    out={'k':k,'audit':audit,'total':sum(g[-1] for g in cells),'phases':[]}
    for ph in [0,1]:
        methods={}
        same,ex=fixed(c,d['obj'][ph],m['obj'])
        for j,tag in enumerate(tags):
            a,b=d['obj'][ph,j],d['empty'][ph,j]
            result=paired(cells,a,b)
            if ph:result['slots'].reverse()
            result.update(full=scorefull(c,a,r),empty=scorefull(empty,b,er))
            if 'twin' in d:result['twin']=twin(c,a,d['twin'][ph,j],same)
            if j==2:
                result.update(exit=ex)
                s=d['obj'][ph,1];u=d['empty'][ph,1]
                result['changes']={}
                for nm,mask in [('fast',c['fast'][3:]),('exposed',c['exposed'][3:]),('all',np.ones_like(c['exposed'][3:]))]:
                    result['changes'][nm]=[avg(abs((a[3:10]-s[3:10])[mask])*255),100*avg((a[3:10]!=s[3:10]).any(-1)[mask]),avg(abs((b[3:10]-u[3:10])[mask])*255)]
            methods[tag]=result
        out['phases'].append(methods)
    q=base/f'res{k}.json'
    tmp=q.with_suffix('.tmp')
    tmp.write_text(json.dumps(out,allow_nan=False));tmp.replace(q)
    print(k,[(tag,*(round(np.mean([p[tag]['all'][z]for p in out['phases']]),2)for z in ['excess','intensity','power'])) for tag in tags],flush=True)
if __name__=='__main__':
    base=Path(sys.argv[1])
    for k in range(20,30):
        if not (base/f'empty{k}.npz').exists():continue
        q=base/f'res{k}.json'
        if q.exists() and q.stat().st_mtime>=max(p.stat().st_mtime for p in base.glob(f'*{k}.npz')):continue
        score(k,base)

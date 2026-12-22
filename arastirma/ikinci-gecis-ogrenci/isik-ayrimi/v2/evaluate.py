"""Evaluate registered candidate and controls. All labelling is outside the display rule."""
from pathlib import Path
import numpy as np
import sys,time,csv,cv2
from unseen import scene,KEYS
from measure import sources as old_sources,targets as old_targets,stable,write
from inputs import vector
from gate import detect,track,local_style
from motion import robust
from balanced import refine
from bol.score import lab,avg,shift,masks,paired,scorefull
from baselines import extrapolate

ROOT=Path('v2')
DEV=(26,27,43,45,47,44,20,21,22,23,24,25,28,29,40,41,42,46)
def cache(k,mode,case):return ROOT/'cache'/f'{case}_{mode}{k}.npz'
def inputs(k,mode,case,c):
    if k>=60:
        with np.load(cache(k,mode,case)) as z:
            assert z['hashes'].shape==(18,)
            sade=z['sade'].astype('f')
            first=z['p1'].astype('f')
            extra=np.stack([extrapolate(x,y.clip(0,1)) for x,y in zip(c['x'],first)])
    else:
        base=Path('lab/cache' if k>=40 else 'bol/live')
        with np.load(base/f'{mode}{k}.npz') as z:
            sade=z['frames'][:,1,:10].astype('f')
        extra=None
    x=c['x']
    m=vector(c,k,case)
    mask=detect(x,m)
    a=track(mask,m)
    hit,clean=robust(x,m)
    b=track(hit,clean)
    result=[]
    for f in sade:
        orig=local_style(x,m,f,a)
        local=orig if np.array_equal(b,a) and np.array_equal(clean,m) else local_style(x,clean,f,b)
        new=refine(x,clean,f,b,local)
        assert np.isfinite(new).all() and new.min()>=0 and new.max()<=1
        assert not (np.any(new!=f,axis=-1)&((b==0)|(b>2))).any()
        result.append(dict(Sade=f,Komsu=orig,Motion=local,V2=new))
    if extra is not None:result.append({'Extra':extra})
    return result

def diagnostic(c,a,z,rr,same):
    pos=c['path'][:,0]
    def at(arr,t):return shift(arr,*(pos[3]-pos[t]))[same]
    unit=at(lab(c['x'][2]),2)-at(lab(c['x'][3]),3)
    unit/=np.maximum(np.linalg.norm(unit,axis=1,keepdims=True),1e-6)
    row={}
    ecount=0;edge=0.
    for t in range(3,10):
        d=at(lab(a[t])-lab(z[t]),t)
        proj=(d*unit).sum(1)
        norm=np.linalg.norm(d,axis=1)
        i=t-2
        row['dir'+str(i)]=100*avg(proj>=2.3)
        row['inv'+str(i)]=100*avg(proj<=-2.3)
        row['area'+str(i)]=100*avg(norm>=2.3)
        row['strength'+str(i)]=avg(np.maximum(0,norm-1))
        if t<=4:
            region=shift(same,*(pos[t]-pos[3]))
            e1,e2=[(a[t]-r[t])*255 for r in rr]
            row['local'+str(i)]=avg((e1*e2)[region])
            for axis in (0,1):
                sel=np.take(region,range(255),axis=axis)&np.take(region,range(1,256),axis=axis)
                diff=(np.diff(e1,axis=axis)*np.diff(e2,axis=axis))[sel]
                ecount+=diff.size
                edge+=diff.sum(dtype='f8')
    assert ecount>0
    row['edge']=edge/ecount
    for metric in ('dir','inv','area','strength'):
        for start,end,tag in [(1,2,'early'),(3,7,'late'),(1,7,'all')]:
            row[metric+'_'+tag]=float(np.mean([row[metric+str(j)] for j in range(start,end+1)]))
    return row

def compute(k,case):
    if k<60:
        c,e,mate=old_sources(k)
        rr=old_targets(k,False)
    else:
        c,e,mate=scene(k),scene(k,empty=True),scene(k,twin=True)
        with np.load(cache(k,'obj','exact')) as z:
            rr=[z[key].astype('f') for key in ('r1009','r2027')]
    assert np.array_equal(c['x'][3:],mate['x'][3:])
    assert np.array_equal(c['x'][~c['fg']],e['x'][~c['fg']])
    cells=masks(c)
    same=stable(c)
    ob,empty,twin=[inputs(k,mode,case,src) for mode,src in zip(('obj','empty','twin'),(c,e,mate))]
    rows=[]
    for ph,(obj,blank,m) in enumerate(zip(ob,empty,twin)):
        repeat={}
        for method,a in obj.items():
            b=blank[method];z=m[method]
            if method=='Motion' and all(np.array_equal(o[method],o['Komsu']) for o in (obj,blank,m)):
                rows.append(dict(repeat['Komsu'],method=method));continue
            r=dict(scene=k,case=case,phase=ph if ph<2 else -1,method=method,same=int(same.sum()))
            r.update(diagnostic(c,a,z,rr,same))
            r.update(scorefull(c,a,rr))
            r.update(paired(cells,a,b)['all'])
            if ph<2:
                changed=np.any(b!=blank['Sade'],axis=-1)
                lights=e['fast']
                r.update(light=int((changed&lights).sum()),light_all=int(lights.sum()),
                         empty_changed=int(changed[3:].sum()),outside=int((np.any(a!=obj['Sade'],axis=-1)&(c['age']==0)).sum()))
            else:r.update(light=-1,light_all=-1,empty_changed=-1,outside=-1)
            repeat[method]=r;rows.append(r)
    return rows
def main():
    cv2.setNumThreads(1)
    name=sys.argv[1]
    groups={'dev':[(k,'exact') for k in DEV],'test':[(k,'exact') for k in KEYS],
            'stress':[(60,'noise'),(61,'noise'),(64,'half'),(65,'half')]}
    path=ROOT/'rows';path.mkdir(exist_ok=True)
    pending=list(groups[name])
    while pending:
        for k,case in pending.copy():
            if k>=60 and not cache(k,'empty',case).exists():continue
            print(time.strftime('%T'),k,case,flush=True)
            write(path/f'{name}{k}.csv',compute(k,case))
            pending.remove((k,case))
        if pending:time.sleep(3)
    print('done',flush=True)
if __name__=='__main__':main()

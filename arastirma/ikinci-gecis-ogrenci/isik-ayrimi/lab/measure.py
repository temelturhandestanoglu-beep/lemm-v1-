"""Measure one scene and one presentation order at a time. No fitting."""
import argparse, csv, time
from pathlib import Path
import numpy as np
from alternating.scenes import scene as legacy, shift
from bol.score import masks, paired, twin, scorefull, ref
from baselines import extrapolate
from gate import candidates, detect, track
from holdout import scene, KEYS
from stress import _flow

CACHE=Path('lab/cache')
MODES=('obj','empty','twin')
ARMS=('Ortak','Sade','Bolgesel','Kapili','Kisa','Komsu')
def sources(k):
    if k>=40:
        c,e,m=scene(k),scene(k,empty=True),scene(k,twin=True)
    else:
        c,e=legacy(k,repo=Path('.')),legacy(k,repo=Path('.'),empty=True)
        m={key:v.copy() for key,v in c.items()}
        for t in range(3):
            d=c['path'][t,0]-c['path'][3,0]
            m['path'][t,1]=c['path'][3,1]+d
            m['fg'][t]=shift(c['fg'][3],*d)
            m['x'][t]=shift(c['x'][3],*d)
    assert np.array_equal(c['x'][3:],m['x'][3:])
    assert np.array_equal(c['x'][~c['fg']],e['x'][~c['fg']])
    return c,e,m

def stable(c):
    same=c['exposed'][3].copy()
    for t in range(3,10):
        dx=c['path'][3,0]-c['path'][t,0]
        same &= ~shift(c['fg'][t],*dx)
        same &= np.all(shift(c['x'][t],*dx)==c['x'][3],axis=2)
    assert same.any()
    return same

def targets(k,blank):
    if k<40:return ref(k,blank)
    with np.load(CACHE/f'{"blank" if blank else "ref"}{k}.npz') as z:
        return z['r1'].astype('f'),z['r2'].astype('f')

def fast(k,mode,c,ph):
    folder=CACHE if k>=40 else Path('bol/live')
    with np.load(folder/f'{mode}{k}.npz') as z:
        assert z['hashes'].shape==((18,) if k>=40 else (2,12))
        o,s,b=z['frames'][ph,:,:10].astype('f')
    mv=_flow(c)
    age=track(detect(c['x'],mv),mv)
    methods=dict(Ortak=o,Sade=s,Bolgesel=b)
    methods.update(candidates(c['x'],mv,s,b,age))
    for name in ('Komsu','Kisa','Kapili'):
        dur={'Komsu':2,'Kisa':1,'Kapili':8}[name]
        changed=np.any(methods[name]!=s,axis=-1)
        assert not np.any(changed&((age==0)|(age>dur)))
    return methods

def control(k,mode,c):
    with np.load(CACHE/f'zero_{mode}{k}.npz') as z:
        first=z['p1'].astype('f')
        extra=np.stack([extrapolate(x,a.clip(0,1)) for x,a in zip(c['x'],first)])
        return dict(Extra=extra,Gercek2=z['p2'].astype('f'))

def measure(k,ph):
    c,e,m=sources(k)
    same=stable(c)
    cells=masks(c)
    r,er=targets(k,False),targets(k,True)
    fun=control if ph<0 else fast
    ob,blank,mate=[fun(k,mode,src,*(() if ph<0 else (ph,))) for mode,src in zip(MODES,(c,e,m))]
    rows=[]
    for method,a in ob.items():
        b,z=blank[method],mate[method]
        result=paired(cells,a,b)
        q=dict(scene=k,phase=ph,method=method,same=int(same.sum()),**result['all'])
        for prefix,data in [('obj',scorefull(c,a,r)),('empty',scorefull(e,b,er))]:
            q.update({prefix+'_'+key:value for key,value in data.items()})
        traj=twin(c,a,z,same)
        for age,point in enumerate(traj,1):
            for name in ['toward','power','area']:
                q[f'twin_{name}{age}']=point[name]
            for name in ['power','cpower','toward','excess']:
                q[f'pair_{name}{age}']=result['ages'][age-1][name]
        for j in (0,1):
            slot=result['slots'][(j+max(ph,0))%2]
            for v in ['power','cpower','toward']:
                q['slot'+'AB'[j]+'_'+v]=slot[v]
        if ph>=0:
            change=np.any(b!=blank['Sade'],axis=-1)
            q.update(light_changes=int((change&e['fast']).sum()),lights=int(e['fast'].sum()),
                     empty_changes=int(change[3:].sum()),obj_changes=int(np.any(a[3:]!=ob['Sade'][3:],axis=-1).sum()))
        rows.append(q)
    return rows

def write(path,rows):
    assert all(np.isfinite(x) for row in rows for x in row.values() if not isinstance(x,str))
    with path.with_suffix('.tmp').open('w') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
    path.with_suffix('.tmp').replace(path)

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('mode',choices=('dev','fast','zero'))
    arg.add_argument('--wait',action='store_true')
    args=arg.parse_args()
    folder=Path('lab/rows')
    folder.mkdir(exist_ok=True)
    for k in (range(20,30) if args.mode=='dev' else KEYS):
        f=folder/f'{args.mode}{k}.csv'
        need=CACHE/f'{"zero_twin" if args.mode=="zero" else "blank"}{k}.npz'
        if args.mode!='dev':
            while not need.exists() and args.wait:time.sleep(3)
            if not need.exists():continue
        print(time.strftime('%T'),k,args.mode,flush=True)
        rows=[row for ph in ((-1,) if args.mode=='zero' else (0,1)) for row in measure(k,ph)]
        write(f,rows)
if __name__=='__main__':main()

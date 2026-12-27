"""Does joint opponent rounding preserve the static budgets and the original event set? CPU only."""
import json,sys
from pathlib import Path
import numpy as np
from summary import D,read,write,sha
import lockmodel as m,cell,calibration as c,nullprobe as ref,lockfit as fit,lockprobe as probe

NAMES=('flint','jasper')
STAGES=('projected','stored','joint','joint_half','joint_stored')

def pins():
    return {**probe.sources(),**fit.pins(),**{k:sha(D/k)for k in ('cell.py','cellcheck.py','evidence/lockprobe.json')}}

def change(stable,u,v):
    a,b=stable&(u>1),stable&(v>1)
    add=np.flatnonzero(b&~a)
    return dict(old=int(a.sum()),new=int(b.sum()),remaining=int((a&b).sum()),removed=int((a&~b).sum()),
                introduced=len(add),first_added=int(add[0]) if len(add) else None,
                peak=int(v[stable].max()),largest_rise=int((v-u)[stable].max()))

def upfront(folder):
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    scores={n:{s:[]for s in STAGES} for n in NAMES}
    counts={n:[] for n in NAMES}
    for style in c.STYLES:
        x,p,q,n1,n3=np.stack(c.read(folder,style,paths))/255.
        assert x.shape==(373248,3)
        out=m.pic(x,p,q)
        for n in NAMES:
            y=out[n]
            t,k=cell.store(q,y)
            z=cell.encode(y)
            counts[n].append(dict(pixels=int((z!=k).any(-1).sum()),peak=float(abs(t-y).max()*255.),
                diff=int((cell.opp(k)!=cell.nearest(cell.opp(y)*255.)).any(-1).sum())))
            for key,row in zip(STAGES,(y,z/255.,t,t.astype(np.float16).astype(float),k/255.),strict=True):
                scores[n][key].append(fit.stats(row,x,q,n1,n3).tolist())
    return scores,counts

def margin(rows,goal):
    assert tuple(rows)==STAGES
    z=np.array(list(rows.values()))
    assert z.shape==(5,3,4) and np.isfinite(z).all() and z.min()>=0.
    if len(goal)==1:z=np.sqrt((z*z).mean(1,keepdims=True))
    return np.min(fit.SIGN*(z[...,:3]-goal),axis=0)

def margins(scores):
    return {n:{str(level):margin(rows,fit.budget(np.array(read('stylebound')['blocks']),m.PLAN[n][0],level)).tolist()
               for level in fit.TARGETS}for n,rows in scores.items()}

def evaluate(a,s):
    x,p,q=a[:,:,1,1].transpose(1,0,2)
    y=m.pic(x,p,q,slot=s,gap=.5,age=0.,usable=False)
    return np.stack([v for n in NAMES for v in (cell.encode(y[n]),cell.store(q,y[n])[1])],1)

def sample():
    b=ref.bank
    patches=b.samples()
    assert b.digest(patches)==b.PIN
    a=patches.astype(float)/1020.
    old=ref.quant(ref.v3(a))
    base=[evaluate(a,s)for s in (0,1)]
    groups={}
    for tag,moves in zip(b.CASES,b.MOVES,strict=True):
        result=groups[tag]={}
        stable=[]
        cases=[[],[]]
        for move in moves:
            w=a.copy()
            w[:,1:,1,1]=(a[:,1:,1,1]*1020.+move)/1020.
            stable.append(ref.delta(old,ref.quant(ref.v3(w)))==0)
            for s in (0,1):cases[s].append(ref.delta(base[s],evaluate(w,s)))
        mask=np.concatenate(stable)
        for s in (0,1):
            mat=np.concatenate(cases[s])
            result[str(s)]={n:change(mask,*mat[:,2*j:2*j+2].T)for j,n in enumerate(NAMES)}
            result[str(s)]['stable']=int(mask.sum())
    return groups

def verify(d):
    assert d['pins']==pins() and d['strength']==3 and d['trust']==.5 and d['train_tiles']==96
    old=read('lockprobe')
    hist=read('lockfit')['history']
    assert d['slack']==margins(d['fit']) and tuple(d['fit'])==NAMES
    for n,stages in d['fit'].items():
        before=hist[m.PLAN[n][0]]['7.38'][-1]['measures']
        assert tuple(stages)==STAGES
        for k in STAGES[:2]:np.testing.assert_allclose(stages[k],before[k],rtol=0.,atol=1.e-10)
        assert len(d['counts'][n])==3
        for r in d['counts'][n]:
            assert 0<=r['diff']<=373248 and 0<=r['pixels']<=373248 and 0<=r['peak']<2.
    assert tuple(d['changes'])==tuple(ref.bank.CASES)
    for tag,groups in d['changes'].items():
        assert tuple(groups)==('0','1')
        for key,rec in groups.items():
            g=old['ordinary']['results'][tag]['50'][key]['all']
            assert rec['stable']==g['stable'] and g['n']==6*ref.bank.N
            for n in NAMES:
                a=rec[n]
                assert a['old']==g['new'][old['names'].index(n)]==a['remaining']+a['removed']
                assert a['new']==a['remaining']+a['introduced']<=g['stable']
                assert (a['first_added'] is None)==(a['introduced']==0)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==1:verify(read('cellcheck'))
    else:
        p=pins()
        sc,cnt=upfront(Path(sys.argv[1]))
        doc=dict(pins=p,strength=3,train_tiles=96,trust=.5,fit=sc,counts=cnt,slack=margins(sc),changes=sample())
        verify(doc)
        write('cellcheck',doc)
        print(doc['slack'])
        for k,r in doc['changes'].items():print(k,r['0'])

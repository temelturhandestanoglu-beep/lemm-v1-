"""Integer RGB neutral-axis bounds. Tiller/Heddle contrasts are diagnostic only."""
import numpy as np
import brakecheck34 as b
from audit26 import save
from summary import D,read,sha

def oracle(x):
    # Relaxed per step. No box or temporal coupling is applied.
    return -((x.sum(-1)+1)//3)

def neutral(x,z,mode):
    diff=z-x
    if mode=='sum':k=(diff.sum(-1)+1)//3
    elif mode=='middle':k=np.sort(diff,axis=-1)[...,1]
    elif mode=='range':k=np.rint((diff.max(-1)+diff.min(-1))/2.).astype(np.int32)
    elif mode=='common':
        k=np.maximum(0,diff.min(-1))+np.minimum(0,diff.max(-1))
    else:raise ValueError(mode)
    k=np.clip(k,-x.min(-1),255-x.max(-1))
    return x+k[...,None]

def movement(a):
    return np.diff(a[0]-a[1],axis=0)

def energy(a):
    return (a*a).sum(-1)

def stats(a,ref,v3,mask):
    step=movement(a)
    cost=energy(step)
    before=energy(movement(ref))
    out=b.signals(a)
    v=b.signals(v3)
    raw=b.signals(ref)
    jump=(v['colour'][0]==0)&(out['colour'][0]>1)
    changed=((out['colour']!=raw['colour']) & mask[None]).sum()
    d=cost-before
    s=step[mask]
    return dict(n=int(mask.sum()),energy=int(cost[mask].sum()),
                lower_bound=int(energy(s+oracle(s)[...,None]).sum()),
                jumps=int(jump[mask].sum()),opponent_changes=int(changed),
                positive=int((d[mask]>0).sum()),negative=int((d[mask]<0).sum()),
                loss=int(np.maximum(0,d[mask]).sum()),gain=int(np.maximum(0,-d[mask]).sum()))

def run():
    b.require(sha(D/'brakecheck34.py')=='87a0e5a10bb15127fb6b452046a5739da3a4ddb32382cf2c3556155e66fe93be','reader')
    bank,source=b.bank(('34a',))
    inputs=b.H.R.read(b.H.INPUT)['cases']
    data={}
    for case in b.B.CASES:
        g=b.geometry(case,inputs[case])
        for net in b.H.R.NETS:
            tag=net+'/'+case
            v3,x,z=(bank[tag][k].astype(np.int32)for k in ('V3','heddle','tiller'))
            methods=dict(V3=v3,heddle=x,tiller=z)
            for mode in ('sum','middle','range','common'):
                a=neutral(x,z,mode)
                b.require(a.min()>=0 and a.max()<=255 and not np.diff(a-x,axis=-1).any(),mode)
                methods[mode]=a
            data[tag]={group:{k:stats(a,x,v3,mask) for k,a in methods.items()}
                       for group,mask in [('full',np.ones_like(g['brake'])),('braking',g['brake']),
                                          ('dark_same',g['brake']&g['same']&g['dark'])]}
    first=next(iter(data.values()))
    totals={k:{m:{f:sum(d[k][m][f] for d in data.values())for f in record}
               for m,record in group.items()}for k,group in first.items()}
    base=read('rudder34brake')['totals']['all']
    for phase,table in totals.items():
        for n,t in table.items():
            if n in ('V3','heddle','tiller'):
                row=base['all_steps' if phase=='full' else phase][n]
                b.require(t['energy']==row['energy'] and t['jumps']==row['scene_jump'] and t['n']==row['n'],n)
            else:b.require(t['opponent_changes']==0 and t['lower_bound']==table['heddle']['lower_bound'],n)
    return dict(scope='paired CPU diagnostic, not a renderer',source=source,
                files={f:sha(D/f)for f in ('brakecheck34.py','neutral39.py','test_neutral39.py','evidence/rudder34brake.json')},
                totals=totals,records=data)

if __name__=='__main__':
    doc=run()
    save(D/'evidence/neutral39.json',doc)
    for k,table in doc['totals'].items():
        print(k)
        for name,z in table.items():print(name,z['energy'],z['lower_bound'],z['jumps'],z['positive'],z['negative'])

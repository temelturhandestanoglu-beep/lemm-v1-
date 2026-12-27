"""Tek kanalda bir kod ilerleyince iki tamsayı renk farkı. Yalnız CPU ve sentetik girdiler."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import cell
from rgbprojection import bounds

D=Path(__file__).resolve().parent
OUT=D/'evidence/qsteps.json'
PINS={'cell.py':'e15c20b08b3859361133029ead335ebe1a6f09e7224bff0b9a181ab06cd890e2',
      'rgbprojection.py':'f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc'}
GAINS=(1024,1120,1139)
# Kodların dört katı. Her yolda X sabit, Q'nun tek kanalı 0 ... 1020.
ANCHORS=np.r_[0:8,508:512,1013:1021]
X4=np.array([64,510,956])
Q4=np.arange(1021)


def pins():
    src={k:hashlib.sha256((D/k).read_bytes()).hexdigest() for k in (*PINS,'qsteps.py','test_qsteps.py')}
    for k,h in PINS.items():
        assert src[k]==h,k
    return src


def target(x,q,gain):
    # Tamsayı hesap. İşaretli farkta yarım eşitlikte yukarı, örn. −0,5 → 0.
    a=cell.opp(x)
    return (1024*a+gain*(cell.opp(q)-a)+2048)//4096


def legal():
    q=Q4/1020.
    lo,hi=bounds(q)
    a,b=q+lo,q+hi
    return a,b,cell.encode(a),cell.encode(b)


def scalar():
    z=Q4/4.
    result={}
    a,b,u,h=legal()
    identity=cell.encode(z/255.)
    for name,v in dict(direct_even=np.rint(z),direct_up=cell.nearest(z),half_even=cell.encode(z/255.)).items():
        steps=(v[4:]-v[:-4]).astype(int)
        assert 0<=steps.min()<=steps.max()<=2
        by_phase=[np.bincount(steps[f::4],minlength=3).tolist() for f in range(4)]
        bad=np.flatnonzero(steps>1)
        assert np.all((u<=v)&(v<=h))
        carried=cell.carry(z/255.,v,a,b)
        np.testing.assert_array_equal(cell.encode(carried),v)
        altered=int(np.count_nonzero(v!=identity))
        result[name]=dict(unreachable=0,identity_changes=altered,centres_changed=1021**3-(1021-altered)**3,
                          full_directed_over=int(2*len(bad)*3*1021**2),
                          counts=np.bincount(steps,minlength=3).tolist(),phases=by_phase,
                          starts_quarters=bad.tolist(),directed_over=int(2*len(bad)))
    return result


def envelope(gain,n):
    num=n*(gain-1024)
    return [num//1024,(num+1023)//1024]


def full_unit():
    # α=1. Bir kanalın tamsayı kısmı her iki sınırdan ve istekten çıkarılabilir.
    # Aynı kesir ve aynı göreli RGB aralığı ⇒ aynı göreli çözüm.
    _,_,u,v=legal()
    keys=np.column_stack((Q4%4,u-Q4//4,v-Q4//4))
    types,ids,counts=np.unique(keys,axis=0,return_inverse=True,return_counts=True)
    ids=ids.ravel()
    size=len(types)
    residual=np.empty((size,size,size,2),np.int32)
    missed=0
    pair=np.indices((size,size)).reshape(2,-1).T
    for i in range(size):
        t=np.column_stack((np.full(len(pair),i),pair))
        frac,lo,hi=types[t].transpose(2,0,1)
        desire=(cell.opp(frac)+2)//4
        code=cell.joint(frac/4.,lo,hi,desire)
        err=cell.opp(code)-desire
        residual[i]=err.reshape(size,size,2)
        missed+=int(np.prod(counts[t],axis=1)[(err!=0).any(1)].sum())
    pairs,hits=np.unique(np.stack((ids[:-4],ids[4:]),1),axis=0,return_counts=True)
    assert int(hits.sum())==1017
    axes={}
    weights=counts[:,None]*counts[None,:]
    for axis,channel in enumerate('RGB'):
        e=np.moveaxis(residual,axis,0)
        unit=cell.opp(np.eye(3,dtype=int)[axis])
        peak=over=total=both=0
        for (a,b),num in zip(pairs,hits,strict=True):
            step=np.max(abs(unit+e[b]-e[a]),axis=-1)
            bad=step>1
            exact=(e[b]==0).all(-1)&(e[a]==0).all(-1)
            peak=max(peak,int(step.max()))
            over+=int(weights[bad].sum()*num)
            both+=int(weights[bad&exact].sum()*num)
            total+=int(weights.sum()*num)
        assert both==0 and total==1017*1021**2
        axes[channel]=dict(edges=total,directed=2*total,over=over,directed_over=2*over,
                           peak=peak,over_both_reachable=both)
    return dict(types=size,pair_types=len(pairs),centres=1021**3,missed=missed,axes=axes,
                directed=sum(x['directed'] for x in axes.values()),
                directed_over=sum(x['directed_over'] for x in axes.values()))


def rows(axis):
    p=np.stack(np.meshgrid(ANCHORS,ANCHORS,Q4,indexing='ij'),axis=-1).reshape(-1,3)
    p[:,[2,axis]]=p[:,[axis,2]]
    return p


def step(v):
    w=v.reshape(-1,1021,2)
    return np.max(abs(w[:,4:]-w[:,:-4]),axis=-1)


def sample(axis,gain,intervals):
    q=rows(axis)
    a,b,u,v=[z[q]for z in intervals]
    want=target(X4,q,gain)
    k=cell.joint(q/4.,u,v,want)
    z=q/1020.
    actual=cell.carry(z,k,a,b)
    assert np.all((a<=actual)&(actual<=b))
    np.testing.assert_array_equal(cell.encode(actual),k)
    got=cell.opp(k)
    # Doğrudan aralık kesişimi ile erişim ölçüsünü kontrol et.
    offset=np.column_stack((want[:,0],np.zeros(len(want),int),want[:,1]))
    misses=(u-offset).max(1)>(v-offset).min(1)
    np.testing.assert_array_equal(misses,(got!=want).any(1))
    ideal,boxed=step(want),step(got)
    assert 1<=ideal.min()<=ideal.max()<=2
    # Yol boyunca etkin fark için teleskopik toplam. Yeşil değişirse iki fark da etkilenir.
    counts=[]
    for f in range(4):
        path=want.reshape(-1,1021,2)[:,f::4,:]
        n=path.shape[1]-1
        cases=[]
        for i in ({0:(0,),1:(0,1),2:(1,)})[axis]:
            r=path[:,:,i]
            jumps=(abs(np.diff(r,axis=1))==2).sum(1)
            np.testing.assert_array_equal(abs(r[:,-1]-r[:,0]),jumps+n)
            lo,hi=envelope(gain,n)
            assert jumps.min()>=lo and jumps.max()<=hi
            cases.append([int(jumps.min()),int(jumps.max())])
        counts.append(dict(length=n,twos=envelope(gain,n),observed=cases))
    raw,final=ideal>1,boxed>1
    touched=misses.reshape(-1,1021)
    affected=touched[:,4:]|touched[:,:-4]
    assert not np.any((ideal!=boxed)&~affected)
    worst=np.unravel_index(np.argmax(boxed),boxed.shape)
    pos=int(worst[0]*1021+worst[1])
    pair=[pos,pos+4]
    return dict(vertices=len(q),unreachable=int(misses.sum()),directed=2*ideal.size,
                target_over=2*int(raw.sum()),target_peak=int(ideal.max()),
                joint_over=2*int(final.sum()),joint_peak=int(boxed.max()),
                added=2*int((final&~raw).sum()),removed=2*int((raw&~final).sum()),
                fp16_missed=0,paths=counts,
                worst=dict(q4=q[pair].tolist(),target=want[pair].tolist(),code=k[pair].tolist(),
                           got=got[pair].tolist(),low=u[pair].tolist(),high=v[pair].tolist()))


def witnesses():
    # Birinci çiftte α=1, iki renk hedefi aynı anda erişilemez.
    # İkinci çiftte her iki hedef erişilebilir, tam özdeşlik önceliği farklı kod gerektirir.
    q4=np.array([[1,1015,1],[1,1019,1],[14,0,0],[18,0,0]])
    a,b,u,v=[z[q4] for z in legal()]
    q=q4/1020.
    want=target(X4,q4,1024)
    codes=cell.joint(q4/4.,u,v,want)
    same,k=cell.store(q,q)
    np.testing.assert_array_equal(same,q)
    np.testing.assert_array_equal(k,cell.encode(q))
    np.testing.assert_array_equal(cell.encode(cell.carry(q,codes,a,b)),codes)
    return [dict(q=(q4[i]/4.).tolist(),a=(255.*a[i]).tolist(),b=(255.*b[i]).tolist(),
                 u=u[i].tolist(),v=v[i].tolist(),target=want[i].tolist(),joint=codes[i].tolist(),
                 identity=k[i].tolist()) for i in range(len(q))]


def run():
    intervals=legal()
    samples={str(g/1024):{name:sample(i,g,intervals)for i,name in enumerate('RGB')} for g in GAINS}
    return dict(inputs=pins(),anchors4=ANCHORS.tolist(),fixed_x4=X4.tolist(),scalar=scalar(),
                gain_one=full_unit(),examples=witnesses(),bank=samples)


def verify(doc):
    if not __debug__:
        raise RuntimeError('Doğrulama etkin olmalı')
    assert doc==run()
    return True


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    if not __debug__:
        raise RuntimeError('Doğrulama etkin olmalı')
    if args.write:
        OUT.write_text(json.dumps(run(),indent=1,allow_nan=False)+'\n')
    else:
        verify(json.loads(OUT.read_text()))

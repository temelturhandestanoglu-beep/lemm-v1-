"""Ek tanı. |Q-X| tepesindeki dört kırılmanın iki FP32 komşusunu ayrı tut."""
from pathlib import Path
import json,tempfile,hashlib
import crownparity as p
import numpy as np

OUT=p.HERE/'evidence/crownknot.json'
SEED=2008037
SHAPE=(4,3,3,2,12,3,3,9,2)
GAPS=np.array([0.,.5,1.],p.F32)
PIN='60c17d3322ac109ed16899768d03a2b55f1b526b870f84f0bf64fb7a5f3d1687'


def samples():
    rng=np.random.default_rng(SEED)
    level,side,axis,sign,case=np.indices(SHAPE[:5]).reshape(5,-1)
    n=len(axis)
    i=np.arange(n)
    width=np.array([p.support.neighbours(z/255.)for z in p.LEVELS],p.F32)[level,side]
    x=rng.integers(65,191,(n,3)).astype(p.F32)/255.
    q=x+rng.uniform(-.875,.875,x.shape).astype(p.F32)*width[:,None]
    # Dört genlikte de z, 2z ve 0 tam temsil edilebilir. 2z-z tepeyi aynen korur.
    near=width*(case%2).astype(p.F32)
    far=width+near
    x[i,axis]=np.where(sign,far,near)
    q[i,axis]=np.where(sign,near,far)
    scale=np.array([.25,.75,-.5,1.5,.375,1.25],p.F32)[case//2,None]
    middle=np.clip(x+scale*(q-x),0.,1.)
    rgb=np.stack([x,middle,q],axis=1)
    np.testing.assert_array_equal(np.max(abs(q-x),axis=-1),width)
    rows=np.zeros((2,n,*SHAPE[5:],8,4),dtype=p.F32)
    rows[...,:3,:3]=rgb[None,:,None,None,None,None]
    rows[...,3,:]=np.nan
    rows[...,1,3]=GAPS[None,None,:,None,None,None]
    rows[...,2,3]=p.AGES[None,None,None,:,None,None]
    rows[...,7,0]=p.CHANGES[None,None,None,None,:,None]
    rows[...,6,3]=[-1.,1.]
    for slot,r in enumerate(rows):
        r[...,0,3]=slot
        for field,k in ((4,slot),(5,1-slot)):
            z=(rgb[:,k+1]-rgb[:,k]).astype(np.float16)
            r[...,field,:3]=z[:,None,None,None,None]
    return rows.reshape(2,-1,8,4)


def by_knot(r,cpu,vk):
    grouped={}
    grid=np.arange(len(r)).reshape(SHAPE)
    for i,z in enumerate(p.LEVELS):
        for j,side in enumerate(('below','exact','above')):
            k=grid[i,j].ravel()
            grouped[str(z)+'/'+side]=p.band.subtotals([p.compare(r[k],cpu[k],vk[k])])
    return grouped


def inputs():
    return {**p.inputs(),'parity_crown':p.sha(p.OUT),
            'crownknot.py':p.sha(Path(__file__)),'test_crownknot.py':p.sha(p.HERE/'test_crownknot.py')}


def run(tmp):
    import crownmodel
    prior=json.loads(p.OUT.read_text())
    hashes=inputs()
    rows=samples()
    path=tmp/'samples.bin'
    rows.tofile(path)
    assert p.sha(path)==PIN
    rows.setflags(write=False)
    exe,results=p.compile_all(tmp)
    expected=[p.reference(crownmodel,'knot',s,r)for s,r in enumerate(rows)]
    pairs={}
    summary={}
    for n in p.NAMES:
        for k,h in results[n].items():
            assert prior['results'][n][k]==h
        cpu=np.stack([item[n]for item in expected])
        out=tmp/'vk.bin'
        scores,driver=p.evaluate(exe,tmp/(n+'.spv'),path,out,rows,cpu)
        assert driver==p.DEVICE==prior['driver']
        vk=np.fromfile(out,dtype=p.F32).reshape(rows.shape)[:,:,3,:3]
        for i,(r,a,b,score)in enumerate(zip(rows,cpu,vk,scores,strict=True)):
            score['knots']=by_knot(r,a,b)
            p.annotate('knot',r,a,b,score)
            where=np.argwhere(a.astype(np.float16)!=b.astype(np.float16))
            score['first_fp16']=p.witness(r,a,b,*where[0])if len(where)else None
            if n in p.NAMES[::2]:
                pairs[i]=a,b
            else:
                gap=r[:,1,3]
                age=r[:,2,3]
                score['pairs']={}
                for label,mask in (('full',(gap==0.)&(age==0.)),('fresh',(gap==0.)&(age>0.)),
                                   ('gap0',gap==0.),('gap1',gap==1.)):
                    score['pairs'][label]={key:p.pair_changes(ref[mask],new[mask])
                        for key,ref,new in zip(('numpy','vulkan'),pairs[i],(a,b),strict=True)}
        results[n]['slots']=scores
        summary[n]=p.band.subtotals(scores)
        print(n,summary[n],flush=True)
    assert hashes==inputs()
    return dict(phase='crown',seed=SEED,bank=PIN,shape=list(SHAPE),thresholds=list(p.LEVELS),
                gap=GAPS.tolist(),age=p.AGES.tolist(),change=p.CHANGES.tolist(),limit_rgb8=p.LIMIT,
                strength=3.,grouped=True,numpy=np.__version__,driver=p.DEVICE,inputs=hashes,
                summary=summary,results=results)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimleri etkinleştir')
    with tempfile.TemporaryDirectory()as tmp:doc=run(Path(tmp))
    OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    if any(row['over_limit']for row in doc['summary'].values()):
        raise SystemExit('Ham eşik aşıldı')
    if any(v['different']for n in p.NAMES[1::2]for s in doc['results'][n]['slots']
           for k in ('full','gap1')for v in s['pairs'][k].values()):
        raise SystemExit('Uç koşul eşitliği sağlanmadı')

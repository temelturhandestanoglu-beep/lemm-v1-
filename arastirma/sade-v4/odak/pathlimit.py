"""Offline lower bounds on the finite output set. No path reconstruction or renderer."""
from pathlib import Path
import sys
import numpy as np
import wallcontrast as c
from summary import D,sha,read,write
COSTS={'A':[1,0,0],'T':[0,1,0],'C':[0,0,1],
       **{f'k{k}':[2**max(-k,0),2**max(k,0),0] for k in range(-6,7)},'all':[1,1,1]}
NAMES=(*c.METHODS,'fresh','other','whole')


def minimum(e):
    m,t,n,d=e.shape
    assert e.dtype.kind=='i'and d==3 and e.dtype.itemsize>=4
    a=abs(e).sum(-1)
    colour=((e[...,[0,2]]-e[...,1:2])**2).sum(-1)
    transitions=[((e[:,None,j-1]-e[None,:,j])**2).sum(-1)for j in range(1,t)]
    bounds={}
    for key,(u,v,w) in COSTS.items():
        node=u*a+w*colour
        cost=node[:,0]
        for age,step in enumerate(transitions,1):
            cost=node[:,age]+(cost[:,None]+v*step).min(0)
        bounds[key]=cost.min(0)
    return bounds


def scores(e):
    a=abs(e).sum((1,3))
    t=(np.diff(e,axis=1)**2).sum((1,3))
    c=((e[...,[0,2]]-e[...,1:2])**2).sum((1,3))
    return {key:u*a+v*t+w*c for key,(u,v,w)in COSTS.items()}


def compare(rows,ctrl,xyz):
    diff=rows-ctrl
    peak=int(diff.argmax())
    return dict(total=int(rows.sum()),control=int(ctrl.sum()),worse=int((diff>0).sum()),
                better=int((diff<0).sum()),loss=int(np.maximum(diff,0).sum()),
                gain=int(np.maximum(-diff,0).sum()),peak=int(diff[peak]),
                xyz=xyz[peak].tolist(),at=[int(rows[peak]),int(ctrl[peak])])


def run_case(out_set,ref,xyz):
    assert out_set.shape==(7,2,6,len(xyz),3)
    assert np.all(out_set[:,1]==out_set[0,1])
    e=out_set[:,0].astype('i4')-out_set[:,1]
    chunks=[minimum(e[:,:,i:i+4096])for i in range(0,len(xyz),4096)]
    fixed=scores(e)
    control=scores((ref[0].astype('i4')-ref[1])[None])
    report={}
    for k in COSTS:
        row=np.concatenate([r[k] for r in chunks])
        assert (row<=fixed[k]).all()
        report[k]=dict(**compare(row,control[k][0],xyz),fixed=fixed[k].sum(1).tolist())
    return report


def sources():
    return {k:sha(D/k)for k in ('pathlimit.py','test_pathlimit.py','PATHLIMIT-PLAN.md','wallcontrast.py',
            'orchardsurface.py','gladesurface.py','evidence/surface_orchard.json','evidence/wallcontrast.json',
            'evidence/earlycontrast.json','evidence/wallspan.json')}


def run(old,late,early):
    inputs=sources()
    docs=[read(n)for n in ('surface_orchard','wallcontrast','earlycontrast')]
    for doc,path in zip(docs,(old,late,early),strict=True):c.check_files(path,doc['capture'])
    rows={}
    for net in c.NETS:
        filename=net+'.bin'
        a=c.old.blocks(old/filename)
        b=c.unpack(np.fromfile(late/filename,np.uint8))
        d=c.unpack(np.fromfile(early/filename,np.uint8))
        for (case,ref),(lc,end),(ec,begin)in zip(a,b,d,strict=True):
            assert case==lc==ec
            key=net+'/'+case
            xyz=c.old.coordinates(case)
            assert np.array_equal(ref[4],end[0]) and np.array_equal(end[0],begin[0])
            assert not np.any((end!=end[:1]).any((0,4))&(begin!=begin[:1]).any((0,4)))
            data=np.concatenate((end,begin[1:]))
            for name,v in zip(NAMES,data,strict=True):
                doc=docs[1]if name in c.METHODS else docs[2]
                assert c.digest(v)==doc['records'][key]['sha'][name]
            assert c.digest(ref[0])==docs[0]['records'][key]['sha']['V3']
            rows[key]=run_case(data,ref[0],xyz)
            print(key,{k:r['total']-r['control']for k,r in rows[key].items()if k in ('A','T','C','all')},
                  [k for k,r in rows[key].items()if r['total']>r['control']],flush=True)
    return dict(pins=inputs,weights=COSTS,names=list(NAMES),rows=rows)


def verify(doc):
    assert doc['pins']==sources()and doc['weights']==COSTS and doc['names']==list(NAMES)
    before=read('wallspan')['results']
    assert tuple(doc['rows'])==tuple(before)
    for key,rows in doc['rows'].items():
        r=before[key]
        assert tuple(rows)==tuple(COSTS)
        for k,d in (('A','trail'),('T','step')):
            assert rows[k]['total']<=r[d]['menu']['total']
            assert rows[k]['control']==r[d]['V3']['total']
            assert rows[k]['fixed'][:4]==[r[d][a]['total']for a in c.METHODS]
        for k,(u,v,w)in COSTS.items():
            s=rows[k]
            assert s['total']==s['control']+s['loss']-s['gain']
            assert s['worse']+s['better']<=r['n'] and s['peak']==s['at'][0]-s['at'][1]
            assert 0<=s['total']<=min(s['fixed'])
            for tag in ('total','control','fixed'):
                z=sum(n*np.asarray(rows[l][tag])for n,l in zip((u,v,w),'ATC',strict=True))
                if tag=='total':assert z<=s[tag]
                else:np.testing.assert_array_equal(z,s[tag])
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==4:
        data=run(*map(Path,sys.argv[1:]))
        assert verify(data)
        write('pathlimit',data)
    elif len(sys.argv)>1:raise SystemExit('Three capture directories required')
    assert verify(read('pathlimit'))

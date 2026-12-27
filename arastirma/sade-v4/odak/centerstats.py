"""İki bölgede ortak müdahale, yerel tepe ve olaysız eşe göre kenar kuvveti."""
import json,os,sys
from pathlib import Path
from types import FunctionType
sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import earlycontrast as ec
from earlycontrast import STATES,CURRENT,STEPS,PLAN,WALL,wc,old,sp,NETS,CASES,SIZES,PRIOR,TAGS,FRAMES
from summary import D,E,read,sha

OUT=E/'centerstats.json'
CENTER='0359b63ddad8e82f2d2801fcca8fe7250f1ee6b2d14e64e49bfbfba082d14f51'
EARLY='21005b8d98c3c8400e8c3bcfd7fd96b67c247389a4765729ed2e741a60bc0300'
METHODS=('plum','sum','balance','coupled')
NAMES=('V3','aspen',*METHODS)
COMPARE=tuple((a,b)for i,a in enumerate(NAMES)for b in NAMES[max(2,i+1):])
ACTIVE='ZPW'
_columns=dict(vars(wc),METHODS=METHODS,NAMES=NAMES)
rowmap=FunctionType(wc.rowmap.__code__,_columns)
changes_for=FunctionType(wc.changes.__code__,_columns)


def sources():
    return {**ec.sources(),**{k:sha(D/k)for k in ('centerstats.py','test_centerstats.py',
        'centerline.py','CENTERLINE-PLAN.md','evidence/earlycontrast.json')}}


def neighbours(xyz,axis):
    # Sağ veya aşağı bir komşu. Açılma karesi eşit olmalı, her çifti tek kez say.
    x,y,t=xyz.T
    lookup=np.full((int(y.max())+2,int(x.max())+2),-1,np.int32)
    lookup[y,x]=np.arange(len(x))
    assert np.count_nonzero(lookup!=-1)==len(x)
    j=lookup[y+int(axis=='y'),x+int(axis=='x')]
    i=np.flatnonzero((j>=0)&(t[j]==t))
    return i,j[i]


def edge_values(pair,i,j):
    # RGB farkları olaylı ve olaysız işlenmiş görüntülerden alınır.
    scene,reference=pair[:,:,j].astype(np.int32)-pair[:,:,i]
    def dot(u,v):return (u*v).sum(-1)
    v,u,p=dot(scene,scene),dot(reference,reference),dot(scene,reference)
    return dict(scene=v,reference=u,dot=p,error=v+u-2*p,
                detail=u>0,weaker=v<u,stronger=v>u,lost=(v==0)&(u>0),
                reversed=p<0,new=(u==0)&(v>0))


def edge_stats(xyz,pixels,early,wall):
    result={}
    for axis in ('x','y'):
        i,j=neighbours(xyz,axis)
        e=early[:,i]|early[:,j]
        w=wall[:,i]|wall[:,j]
        # Bir ucu erken ve diğeri geç olanlar ayrı.
        sections=dict(early=e&~w,late=w&~e,mixed=e&w,outside=~(e|w))
        values={k:edge_values(v,i,j)for k,v in pixels.items()}
        result[axis]=dict(pairs=len(i),groups={
            k:dict(count=m.sum(1).tolist(),stats={
                name:{metric:(data*m).sum(1).tolist()for metric,data in f.items()}
                for name,f in values.items()})for k,m in sections.items()})
    return result


def windows(xyz,contrasts,masks):
    # Her tanık pencerede hangi durumlar birlikte bulunuyor?
    x,y,start=xyz.T
    for rec in contrasts.values():
        for key in ('worst','worst_step','worst_chroma'):
            hit=rec[key]['patch']
            j=hit['age']-1
            select=(abs(x-hit['x'])<=2)&(abs(y-hit['y'])<=2)&(start==hit['frame']-j)
            assert select.sum()==25
            state=lambda k:masks[k][j,select]
            if key=='worst_step':
                counts={a+b:int((masks[a][j-1,select]&state(b)).sum())for a in STATES for b in STATES}
            else:counts={k:int(state(k).sum())for k in STATES}
            hit['states']={k:v for k,v in counts.items()if v}


def analyse(case,previous,ref,now):
    xyz=old.coordinates(case)
    assert len(xyz)==SIZES[case] and old.NAMES.index('plum')==4 and len(ref)==7
    flags,_,_,wall=old.planes(ref[-1],xyz)
    early,slot,masks=ec.groups(flags,wall)
    gate=early|wall
    np.testing.assert_array_equal(ref[4],now[0])
    pixels={k:ref[old.NAMES.index(k)]for k in NAMES[:3]}
    pixels.update(dict(zip(METHODS[1:],now[1:],strict=True)))
    hashes={k:wc.digest(v)for k,v in pixels.items()}
    for k in NAMES[:3]:assert hashes[k]==previous['sha'][k]
    fields={k:sp.fields(v)for k,v in pixels.items()}
    stages=sp.stage(gate)
    scores={k:sp.reduce_metrics(v,stages)for k,v in fields.items()}
    levels,paths=ec.split_groups(masks,slot,fields)
    contrasts={a+'/'+b:wc.contrast(fields,xyz,gate,slot,a,b)for a,b in COMPARE}
    windows(xyz,contrasts,masks)
    changes=changes_for(pixels,gate,slot)
    for m,c in changes.items():
        delta=(pixels[m][0]!=pixels['plum'][0]).any(-1)
        c['parts']={k:wc.slots(delta&masks[k],slot)for k in ACTIVE}
    return dict(n=len(xyz),active=gate.sum(1).tolist(),by_slot=wc.slots(gate,slot),
                sha=hashes,marker=wc.digest(ref[-1]),changes=changes,scores=scores,
                means={k:old.means(v['all'],len(xyz))for k,v in scores.items()},
                transitions=wc.summarize_error(fields,gate,slot),levels=levels,paths=paths,
                contrasts=contrasts,spots=ec.witnesses(contrasts,xyz,pixels,slot,masks),
                edges=edge_stats(xyz,pixels,early,wall)if case=='dark/walk30'else None)


def collect(before,after):
    import centerline as capture
    prior=read('surface_orchard')
    pins=sources()
    assert pins['evidence/surface_orchard.json']==PRIOR and pins['evidence/wallcontrast.json']==WALL
    assert pins['CENTERLINE-PLAN.md']==CENTER and pins['evidence/earlycontrast.json']==EARLY
    assert before.resolve()!=after.resolve()
    archive=prior['capture']
    local=json.loads((after/'record.json').read_text())
    wc.check_files(before,archive)
    wc.check_files(after,local)
    assert capture.NAMES==METHODS and local['sources']==capture.sources()
    assert local['host']==sha(after/'surface')
    assert (after/'surface.cpp').read_text()==capture.harness((before/'surface.cpp').read_text())
    for name,text in capture.laws((before/'plum/v.comp').read_text()).items():
        assert (after/name/'v.comp').read_text()==text
    doc=dict(sources=pins,capture=local,strength=3.,frames=FRAMES,log={},records={})
    for net in NETS:
        lines=(after/(net+'.txt')).read_text().splitlines()
        assert lines[0]==old.DEVICE and lines[-1]=='ADONE 384 frames 4 scenes 0 locked'
        assert not any('ERROR'in line for line in lines)
        rows=doc['log'][net]=[line for line in lines if line.startswith(old.TAGS)]
        assert len(rows)==48
        rowmap(net,rows,prior)
        previous=old.blocks(before/(net+'.bin'))
        new=wc.unpack(np.fromfile(after/(net+'.bin'),np.uint8))
        for (key,ref),(case,data)in zip(previous,new,strict=True):
            assert key==case
            tag=net+'/'+case
            rec=analyse(case,prior['records'][tag],ref,data)
            doc['records'][tag]=rec
            print(tag,{m:round(v['temporal'],6)for m,v in rec['means'].items()},flush=True)
    assert sources()==pins
    wc.check_files(before,archive)
    wc.check_files(after,local)
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=3:raise SystemExit('centerstats.py ESKI_DIZIN YENI_DIZIN')
    doc=collect(*map(Path,sys.argv[1:]))
    from test_centerstats import verify
    verify(doc)
    OUT.write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')
    print(doc['frames'],sha(OUT))

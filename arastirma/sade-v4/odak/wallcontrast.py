"""Duvar taşımasını Plum içinde yalıt. Yalnız önceden kaydedilmiş iki ham diziyi okur."""
from pathlib import Path
import hashlib,json,os,sys
sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import wallcapture as capture
import orchardsurface as old
import stillpair as sp
from gladesurface import partition,worst
from summary import D,E,read,sha

OUT=E/'wallcontrast.json'
PRIOR='3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c'
NETS=old.NETS
CASES=old.CASES
SIZES=old.SIZES
METHODS=('plum','plain','full','phase')
NAMES=('V3','aspen',*METHODS)
COMPARE=tuple((m,n)for m in NAMES[:2]for n in METHODS)+(
    ('plain','plum'),('plain','full'),('plain','phase'),('plum','full'),('plum','phase'),('full','phase'))
TAGS=sp.TAGS
FRAMES=len(NETS)*len(CASES)*len(METHODS)*2*12


def digest(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def sources():
    return {k:sha(D/k)for k in ('wallcontrast.py','test_wallcontrast.py','wallcapture.py','WALLCONTRAST-PLAN.md',
            'orchardsurface.py','boughsurface.py','gladesurface.py','stillpair.py','test_stillpair.py',
            'test_orchardsurface.py','evidence/surface_orchard.json','evidence/parity_orchard.json')}


def unpack(data):
    assert data.ndim==1 and data.dtype==np.uint8
    methods=len(METHODS)
    assert len(data)==methods*36*sum(SIZES.values())
    for case in CASES:
        n=SIZES[case]
        raw,data=data[:methods*36*n],data[methods*36*n:]
        yield case,raw.reshape(methods,2,6,n,3)
    assert not data.size


def check_files(path,meta):
    assert json.loads((path/'record.json').read_text())==meta
    assert meta['device']==old.DEVICE and set(meta['files'])==set(NETS)
    assert meta['generated']==old.generated(path)
    for net in NETS:
        actual=dict(trace=sha(path/(net+'.bin')),log=sha(path/(net+'.txt')))
        assert actual==meta['files'][net]


def rowmap(net,lines,prior):
    now=old.selected(lines,METHODS)
    before=old.selected(prior['log'][net],NAMES[:3])
    for key,row in old.selected(lines,('plum',)).items():
        # AROW'daki iki fark sayacı ilk yönteme göre hesaplanır. Eski başlangıç V3.
        if key[-1]=='AROW':
            x,y=row.split()[4:],before[key].split()[4:]
            assert len(x)==len(y)==20
            for j,(a,b)in enumerate(zip(x,y,strict=True)):
                if j in (0,1,16,17,18):assert float(a)==0.
                else:assert a==b
        else:assert row==before[key]
    return {**before,**now}


def slots(mask,slot):
    return np.column_stack(((mask&~slot).sum(1),(mask&slot).sum(1))).tolist()


def summarize_error(fields,w,slot):
    masks=sp.stage(w)
    output={}
    for t,m in masks.items():
        by_phase=[]
        for phase in (0,1):
            mask=m&(slot[1:]==phase)
            by_phase.append(dict(count=mask.sum(1).tolist(),
                sse={k:(f['movement']*mask).sum(1).tolist()for k,f in fields.items()}))
        output[t]=dict(count=m.sum(1).tolist(),phases=by_phase)
    return output


def extremes(diff,xyz,fields,metric,w,slot):
    events=worst(diff,xyz)
    x,y,start=xyz.T
    steps=metric=='movement'
    for size,hit in events.items():
        rad=2 if size=='patch'else 0
        idx=hit['age']-1
        mask=(np.abs(x-hit['x'])<=rad)&(np.abs(y-hit['y'])<=rad)&(start==hit['frame']-idx)
        assert mask.sum()==(2*rad+1)**2
        hit['scores']={n:int(f[metric][idx-int(steps),mask].sum())for n,f in fields.items()}
        hit['active']=w[idx-int(steps):idx+1,mask].sum(1).tolist()
        hit['slot']=int(slot[idx,mask][0])
        assert hit['slot']==hit['frame']%2
    return events


def contrast(fields,xyz,w,slot,a,b):
    result={}
    for k in ('absolute','movement','away','chroma'):
        diff=fields[b][k]-fields[a][k]
        if k in ('movement','away'):masks=sp.stage(w)
        else:masks={'off':~w,'on':w}
        result[k]={key:partition(diff,mask)for key,mask in masks.items()}
        if k!='away':
            peak=extremes(diff,xyz,fields,k,w,slot)
            result[{'movement':'worst_step','absolute':'worst','chroma':'worst_chroma'}[k]]=peak
    return result


def changes(pixels,w,slot):
    out={}
    for name in METHODS[1:]:
        difference=pixels[name].astype(np.int32)-pixels['plum']
        affected=difference!=0
        moved=affected[0].any(-1)
        out[name]=dict(scene_total=int(abs(difference[0]).sum()),
                       control_total=int(abs(difference[1]).sum()),
                       residual_total=int(abs(difference[0]-difference[1]).sum()),
                       control=int(affected[1].sum()),outside=int(affected[0][~w].sum()),
                       channels=affected[0].sum((1,2)).tolist(),pixels=moved.sum(1).tolist(),
                       by_slot=slots(moved,slot))
    return out


def analyse(case,previous,ref,now):
    xyz=old.coordinates(case)
    assert len(xyz)==SIZES[case]
    flags,_,_,w=old.planes(ref[-1],xyz)
    slot=flags[0,...,5]
    assert old.NAMES.index('plum')==4 and len(ref)==7
    np.testing.assert_array_equal(ref[4],now[0])
    pixels={k:ref[old.NAMES.index(k)]for k in NAMES[:3]}
    pixels.update(dict(zip(METHODS[1:],now[1:],strict=True)))
    hashes={k:digest(v)for k,v in pixels.items()}
    for k in NAMES[:3]:assert hashes[k]==previous['sha'][k]
    fields={k:sp.fields(v)for k,v in pixels.items()}
    masks=sp.stage(w)
    scores={k:sp.reduce_metrics(v,masks)for k,v in fields.items()}
    values={k:old.means(v['all'],len(xyz))for k,v in scores.items()}
    stages=summarize_error(fields,w,slot)
    contrasts={a+'/'+b:contrast(fields,xyz,w,slot,a,b)for a,b in COMPARE}
    spots={}
    for rec in contrasts.values():
        for key in ('worst','worst_step','worst_chroma'):
            p=rec[key]['pixel']
            x,y=p['x'],p['y']
            idx=str(x)+'/'+str(y)
            if idx in spots:continue
            i,=np.flatnonzero((xyz[:,0]==x)&(xyz[:,1]==y))
            spots[idx]=dict(start=int(xyz[i,2]),wall=w[:,i].tolist(),slot=slot[:,i].astype(int).tolist(),
                    signed={m:(v[0,:,i].astype(np.int32)-v[1,:,i]).tolist()for m,v in pixels.items()})
    return dict(n=len(xyz),wall=w.sum(1).tolist(),by_slot=slots(w,slot),sha=hashes,
                marker=digest(ref[-1]),changes=changes(pixels,w,slot),scores=scores,means=values,
                transitions=stages,contrasts=contrasts,spots=spots)


def collect(before,after):
    prior=read('surface_orchard')
    assert sha(E/'surface_orchard.json')==PRIOR
    assert before.resolve()!=after.resolve()
    pins=sources()
    assert pins['WALLCONTRAST-PLAN.md']=='13f3ee00ab6a32c37b3c2912362759db048ae46484deaa422a6140d8e6f4a5ee'
    archive=prior['capture']
    local=json.loads((after/'record.json').read_text())
    check_files(before,archive)
    check_files(after,local)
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
        new=unpack(np.fromfile(after/(net+'.bin'),np.uint8))
        for (key,ref),(case,data)in zip(previous,new,strict=True):
            assert key==case
            tag=net+'/'+case
            rec=analyse(case,prior['records'][tag],ref,data)
            doc['records'][tag]=rec
            print(tag,{m:round(v['temporal'],6)for m,v in rec['means'].items()},flush=True)
    assert sources()==pins
    check_files(before,archive)
    check_files(after,local)
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=3:raise SystemExit('wallcontrast.py ESKI_DIZIN YENI_DIZIN')
    doc=collect(*map(Path,sys.argv[1:]))
    from test_wallcontrast import verify
    verify(doc)
    OUT.write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')
    print(doc['frames'],sha(OUT))

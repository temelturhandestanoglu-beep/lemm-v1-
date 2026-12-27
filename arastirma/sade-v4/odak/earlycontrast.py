"""Geçersiz geçmişte Plum duvarının iki payını ayrı inceleyen RGB8 ölçümü."""
import json,os,sys
from pathlib import Path
from types import FunctionType
sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import wallcontrast as wc
from wallcontrast import old,sp,NETS,CASES,SIZES,PRIOR,TAGS,FRAMES
from summary import D,E,read,sha

OUT=E/'earlycontrast.json'
PLAN='698f148546afc4c7f265f014f1310b934287b7f1e00918e7cf2ccbef751e874a'
WALL='7b4219a45103c04331a964b8c3540e45e29f5f221180b4ae5a75bd1cea263b2e'
METHODS=('plum','fresh','other','whole')
NAMES=('V3','aspen',*METHODS)
COMPARE=tuple((a,b)for i,a in enumerate(NAMES)for b in NAMES[max(2,i+1):])
# Z/P erken ve güven sıfır/pozitif. W geçerli duvar. T/O geri kalan sıfır/pozitif güven.
STATES=('Z','P','W','T','O')
CURRENT=('absolute','chroma')
STEPS=('movement','away')


def sources():
    return {**wc.sources(),**{k:sha(D/k)for k in ('earlycontrast.py','test_earlycontrast.py',
        'earlycapture.py','EARLYCONTRAST-PLAN.md','evidence/wallcontrast.json')}}


def groups(flags,wall):
    n,_,gap0,valid,zero,slot=np.moveaxis(flags[0],-1,0)
    early=n&gap0&~valid
    assert not (early&wall).any()and not (zero&wall).any()
    rest=~(early|wall)
    masks=dict(zip(STATES,(early&zero,early&~zero,wall,rest&zero,rest&~zero),strict=True))
    assert np.all(sum(m.astype(np.uint8)for m in masks.values())==1)
    return early,slot,masks


def detail(mask,slot,fields,metrics):
    # Her yaş veya adım için iki yuvayı ayrı tut. Adımlarda sonraki yuvayı kullan.
    def totals(f):
        total=(f*mask).sum(1)
        one=(f*(mask&slot)).sum(1)
        return np.column_stack((total-one,one)).tolist()
    return dict(count=wc.slots(mask,slot),
                sums={k:{m:totals(v[k])for m,v in fields.items()}for k in metrics})


def split_groups(masks,slot,fields):
    levels={k:detail(m,slot,fields,CURRENT)for k,m in masks.items()}
    stages={}
    for a,m in masks.items():
        for b,n in masks.items():
            select=m[:-1]&n[1:]
            if select.any():stages[a+b]=detail(select,slot[1:],fields,STEPS)
    return levels,stages


# Yakalamadaki gibi özel ad alanı. Önceki denetleyicinin yalnız sütun adlarını uyarla.
_columns=dict(vars(wc),METHODS=METHODS,NAMES=NAMES)
rowmap=FunctionType(wc.rowmap.__code__,_columns)
changes_for=FunctionType(wc.changes.__code__,_columns)


def witnesses(contrasts,xyz,pixels,slot,masks):
    coords=set()
    for rec in contrasts.values():
        for key in ('worst','worst_step','worst_chroma'):
            hit=rec[key]['pixel']
            coords.add((hit['x'],hit['y']))
    spots={}
    for x,y in sorted(coords):
        i,=np.flatnonzero((xyz[:,0]==x)&(xyz[:,1]==y))
        states=''.join(next(k for k,m in masks.items()if m[t,i])for t in range(6))
        spots[f'{x}/{y}']=dict(start=int(xyz[i,2]),states=states,slot=slot[:,i].astype(int).tolist(),
            signed={k:(v[0,:,i].astype(np.int32)-v[1,:,i]).tolist()for k,v in pixels.items()})
    return spots


def analyse(case,previous,ref,now):
    xyz=old.coordinates(case)
    assert len(xyz)==SIZES[case] and old.NAMES.index('plum')==4 and len(ref)==7
    flags,_,_,wall=old.planes(ref[-1],xyz)
    early,slot,masks=groups(flags,wall)
    np.testing.assert_array_equal(ref[4],now[0])
    pixels={k:ref[old.NAMES.index(k)]for k in NAMES[:3]}
    pixels.update(dict(zip(METHODS[1:],now[1:],strict=True)))
    hashes={k:wc.digest(v)for k,v in pixels.items()}
    for k in NAMES[:3]:assert hashes[k]==previous['sha'][k]
    fields={k:sp.fields(v)for k,v in pixels.items()}
    stages=sp.stage(early)
    scores={k:sp.reduce_metrics(v,stages)for k,v in fields.items()}
    levels,paths=split_groups(masks,slot,fields)
    contrasts={a+'/'+b:wc.contrast(fields,xyz,early,slot,a,b)for a,b in COMPARE}
    changes=changes_for(pixels,early,slot)
    for m,c in changes.items():
        delta=(pixels[m][0]!=pixels['plum'][0]).any(-1)
        c['early']={k:wc.slots(delta&masks[k],slot)for k in ('Z','P')}
    # Son, kuantalanmış RGB8 değişimi iki ayrı etkinin toplamına ne sıklıkta eşit?
    p,f,r,whole=(pixels[k][0].astype(np.int32)for k in METHODS)
    interaction=whole+p-f-r
    failed=(interaction!=0).any(-1)
    assert not failed[~early].any()
    nonlinear=dict(pixels=wc.slots(failed,slot),peak=int(abs(interaction).max()),
                   absolute=abs(interaction).sum((1,2)).tolist())
    return dict(n=len(xyz),nonlinear=nonlinear,early=early.sum(1).tolist(),by_slot=wc.slots(early,slot),
                sha=hashes,marker=wc.digest(ref[-1]),changes=changes,scores=scores,
                means={k:old.means(v['all'],len(xyz))for k,v in scores.items()},
                transitions=wc.summarize_error(fields,early,slot),levels=levels,paths=paths,
                contrasts=contrasts,spots=witnesses(contrasts,xyz,pixels,slot,masks))


def collect(before,after):
    import earlycapture as capture
    prior=read('surface_orchard')
    pins=sources()
    assert pins['evidence/surface_orchard.json']==PRIOR and pins['evidence/wallcontrast.json']==WALL
    assert pins['EARLYCONTRAST-PLAN.md']==PLAN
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
    if len(sys.argv)!=3:raise SystemExit('earlycontrast.py ESKI_DIZIN YENI_DIZIN')
    doc=collect(*map(Path,sys.argv[1:]))
    from test_earlycontrast import verify
    verify(doc)
    OUT.write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')
    print(doc['frames'],sha(OUT))

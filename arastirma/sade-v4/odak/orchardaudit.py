"""Recompute or verify the paired evidence, including every earlier V3 control."""
import json,sys,subprocess
import numpy as np
from summary import D,E,ROOT,read,write,groups,sha,replay
import audit,jointaudit,boughaudit

PHASE='orchard'
NEW=groups[PHASE][1].split()
SERIES=[*boughaudit.SERIES,PHASE]


def scores():
    import orchardlight
    m=json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(m['files'])==46 and all(v['negative']==9 for v in m['files'].values())
    assert audit.prune(m,PHASE)==read('bough_motion')
    audit.extras[PHASE]='İki renk ekseni'
    try:rows,bad=audit.detail(PHASE,m,collect_rejected=True)
    finally:del audit.extras[PHASE]
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    jointaudit.keep_extrema(m,bad)
    for n in NEW:
        for g in ('dark','hue'):
            for k,v in m['steps'][g][n].items():
                if not k.endswith('decay') and v['worse']:bad[n]['steps/'+g+'/'+k]=v['worse']
    light=orchardlight.run(m)
    write('orchard_summary',rows)
    (E/'orchard_motion.json').write_text(json.dumps(m,allow_nan=False,separators=(',',':'))+'\n')
    write('orchardlight',light)
    return rows,bad


def numeric(bad):
    import test_orchardparity as test
    import test_orchardsurface
    assert test_orchardsurface.verify(read("surface_orchard"))
    assert sha(D/'rgbprojection.py')=='f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc'
    doc=read('parity_orchard')
    test.verify(doc)
    old=jointaudit.numerical(PHASE,bad)
    cost=read('cost-orchard')
    for n in NEW:
        assert doc['results'][n]['clean']==cost[n]['source']
        a=doc['summary'][n]
        assert a['common']['over_limit']==old[n]['over']
        for part in ('overall',):
            for key in ('over_limit','rgb8_changed','fp16_changed'):
                if a[part][key]:bad[n]['parity/'+part+'/'+key]=a[part][key]
        if n in NEW[1::2]:
            by_bank=doc['results'][n]
            for path in ('numpy','vulkan'):
                parts=[s['surface_pairs']['fresh'][path] for v in by_bank.values() if isinstance(v,list) for s in v]
                assert sum(r['channels'] for r in parts)==sum(entry[-1]['fresh'] for v in test.masks().values() for entry in v)
                for k in ('different','fp16','rgb8'):
                    changed=sum(r[k] for r in parts)
                    if changed:bad[n]['gap0/fresh/'+path+'/'+k]=changed
    return doc['summary']


def fixed(bad):
    import orchardenergy
    mat=read('material_orchard')
    for f,h in mat['sha256'].items():
        p=D/'orchardmodel.py' if f=='candidate/0/orchardmodel.py' else D.parent/f
        assert sha(p)==h,f
    energy=read('energy_orchard')
    orchardenergy.verify(energy,read('energy_bough'))
    stills=read('stills_orchard')
    for part in ('test','fit'):
        assert stills[part]['V3']==read('stills_bough')[part]['V3']
        for n in NEW:
            for k in ('N1','N3'):
                row=energy[part]['all']['comparison'][n]['vs']['V3'][k]
                if row['worse']:bad[n][part+'/target/'+k]=row['worse']
            for k,v in energy[part]['relative_passes'][n].items():
                if v<9:bad[n][part+'/style/'+k]=9-v
    for target,v in mat['targets'].items():
        before=read('material_bough')['targets'][target]
        for now,old in [(v['all'],before['all'])]+[(r,before['styles'][k])for k,r in v['styles'].items()]:
            for n in ('V3','shield'):
                if n in old['methods']:assert old['methods'][n]==now['methods'][n]
    for split,conditions in energy['surface_orchard'].items():
        for condition,both in conditions.items():
            for n,r in both.items():
                for k,v in r['vs'].items():
                    if v['worse']:bad[n]['paired/'+split+'/'+condition+'/'+k]=v['worse']
    return jointaudit.pictures(PHASE,bad,energy)


def long_run(bad):
    import orchardlong
    data=orchardlong.check()
    result={}
    for n in NEW:
        j=data['names'].index(n)
        result[n]={}
        for g,r in data['groups'].items():
            for k,t in r.items():
                if t['worse'][j]:bad[n]['long/'+g+'/'+k]=t['worse'][j]
            count=sum(t[g]['new_over1'][j] for t in data['cases'].values())
            if count:bad[n]['long/'+g+'/new']=count
            result[n][g]=count
    return result


def sequences(bad):
    import orchardpaired as paired,driftwall
    import test_chase as ch
    import test_veil as ref
    import test_ridge as rg
    import test_prism as prism,orchardcanopy
    records={}
    scenes=[]
    for label,frames in (('chase',1152),('glint',1584),('driftwall',1008),('fern',896),('ridge',1088)):
        doc=read(label+'_orchard')
        paired.check(label,doc)
        scenes.append((label,doc,paired.SCENES[label].G.STREAMS,frames))
    old=read('canopy_orchard')
    orchardcanopy.check(old)
    scenes.append(('canopy',old,prism.prior.G.STREAMS,928))
    import orchardprism,orchardlattice,test_latticewall as lw,test_loopshade as loop
    for label,lib,frames in (('prism',orchardprism,768),('latticewall',orchardlattice,848),('loopshade',loop.c,816)):
        trial=read(label if label=='loopshade' else label+'_orchard')
        assert trial['scene']==lib.check_scene() and trial['scene']['sha256']==lib.SCENE
        assert trial['sha256']==lib.sources() and trial['names']==lib.NAMES
        if label!='loopshade':lib.verify(trial)
        scenes.append((label,trial,lib.G.STREAMS,frames))
    for label,doc,streams,frames in scenes:
        for stream in streams:
            data=doc if stream=='event' else doc[stream]
            assert len(data['cases'])==32 and data['names'][-4:]==NEW
            assert sum(t['frames']for t in data['cases'].values())==frames
            for code in driftwall.CODES:
                section=records[label+'/'+stream+'/'+code]={}
                for zone,first in next(iter(data['cases'].values()))[code].items():
                    fields=section[zone]={}
                    rows=[case[code][zone]for case in data['cases'].values()]
                    if zone in doc['scene']['counts']:
                        assert sum(r['n'] for r in rows)==doc['scene']['counts'][zone]
                    elif label=='fern' and zone=='alias_flat':
                        assert sum(r['n'] for r in rows)==doc['scene']['counts']['alias']-doc['scene']['counts']['alias_neighbours']
                    elif label=='fern' and zone=='other':
                        assert sum(r['n'] for r in rows)==sum(g['other_equal']+g['other_unequal']for g in doc['scene']['by_guide'].values())
                    elif label in ('driftwall','fern'):
                        assert sum(r['n'] for r in rows)==sum(g[zone] for g in doc['scene']['by_guide'].values())
                    for k,v in first.items():
                        if not isinstance(v,list):continue
                        if k=='delta':
                            avg=np.average([r[k]for r in rows],weights=[r['steps']for r in rows],axis=0)
                        else:
                            avg=(loop if label=="loopshade" else lw if label=="latticewall" else rg if label in ('ridge','canopy','prism') else ch).aggregate(data,code,zone,k)
                        losses=ref.worse(data,code,zone,k)
                        assert len(avg)==len(data['names']) and np.isfinite(avg).all()
                        fields[k]=dict(values=avg.tolist(),losses=losses.tolist())
                        # Absolute output detail is descriptive. Both loss and excess are checked separately.
                        if k=='output_detail':continue
                        for n,t in zip(NEW,losses[-4:],strict=True):
                            if t:bad[n]['/'.join((label,stream,code,zone,k))]=int(t)
    return records


def probes(bad):
    import orchardprobe as pp,orchardage,orchardsteps
    import orchardjac
    orchardjac.verify(read('orchardjac'),read('orchardprobe'))
    steps=read('orchardsteps')
    assert steps['names']==orchardsteps.NAMES
    orchardsteps.verify(steps)
    for key,row in orchardage.verify(read('orchardage')).items():
        for n,j in zip(NEW,row['all']['new'],strict=True):
            if j:bad[n]['age/'+key]=j
    for key,row in pp.check(read('orchardprobe')).items():
        for n,j in zip(NEW,row['all']['new'][-4:],strict=True):
            if j:bad[n]['probe/'+key]=j


def research():
    import test_exposurepair,pairerror
    assert test_exposurepair.verify(read('exposurepair'))
    assert pairerror.verify(read('pairerror'))
    import test_fastpair,endspan,orbitfit,orbitguard,fieldscore
    assert test_fastpair.verify(read("fastpair"))
    endspan.verify(read("endspan"))
    assert orbitfit.verify(read("orbitfit")) and orbitguard.verify(read("orbitguard"))
    assert fieldscore.verify(read("fieldscore"))
    import heldfield,guardprobe
    assert heldfield.verify(read("heldfield")) and guardprobe.verify(read("guardprobe"))


def verify():
    research()
    rows,bad=scores()
    detail=dict(parity=numeric(bad),material=fixed(bad),long=long_run(bad),scenes=sequences(bad))
    probes(bad)
    past=('all','joint','tonal','flow','band','nullspace','gap','spectrum','support','lock','grove','crown','glade','bough')
    earlier={}
    together=read('all')
    for k in past:
        losses=read(k+'_regressions')
        assert not earlier.keys()&losses.keys()
        earlier.update(losses)
        if k!='all':together.extend(read(k+'_summary')[2:])
    together+=rows[2:]
    assert all(earlier.values()) and len(earlier)==87 and len(together)==93
    assert not bad.keys()&earlier.keys() and set(earlier)|set(bad)=={r['name']for r in together[2:]}
    write('orchard_regressions',bad)
    write('orchard_extra',detail)
    print('23 seri, 46 iş, 414 bozuk kayıt reddedildi. Kayıp içeren yeni aday sayısı',sum(map(bool,bad.values())))
    return bad


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'boughaudit.py'],check=True,cwd=ROOT)
    bad=verify()
    if '--require-clean' in sys.argv:
        if all(bad.values()):sys.exit('Reddedildi. Dört yeni adayın her birinde doğrulanmış görüntü kayıpları var.')
        sys.exit('Hareketli NVIDIA ve gerçek donanım ölçümleri eksik.')

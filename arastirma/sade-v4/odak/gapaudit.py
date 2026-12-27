"""Replay the three independent sources for the series-15 comparison."""
import json
import subprocess
import sys

import numpy as np
from summary import D,E,ROOT,groups,read,write,replay,sha
import audit,jointaudit,nullaudit

PHASE='gap'
NEW=groups[PHASE][1].split()
PARENTS=('helium','horizon','helium','horizon')
SERIES=[*nullaudit.SERIES,PHASE]


def scores():
    import gaplight
    m=json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(m['files'])==30 and all(v['negative']==9 for v in m['files'].values())
    assert audit.prune(m,PHASE)==read('nullspace_motion')
    audit.extras[PHASE]='Tek katkı'
    try:
        rows,bad=audit.detail(PHASE,m,collect_rejected=True)
    finally:
        del audit.extras[PHASE]
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    jointaudit.keep_extrema(m,bad)
    for n in NEW:
        for group in ('dark','hue'):
            for metric,r in m['steps'][group][n].items():
                if not metric.endswith('decay') and r['worse']:
                    bad[n]['steps/'+group+'/'+metric]=r['worse']
    light=gaplight.run(m)
    write('gap_summary',rows)
    (E/'gap_motion.json').write_text(json.dumps(m,allow_nan=False,separators=(',',':'))+'\n')
    write('gaplight',light)
    return rows,bad


def numeric(bad):
    import gapparity as gp
    import bandparity as bp
    doc=read('parity_gap')
    for key,val in gp.inputs().items():assert doc['sha256'][key]==val,key
    for k in bp.BANKS:assert doc['sha256'][k]==read('parity_nullspace')['sha256'][k]
    old=jointaudit.numerical(PHASE,bad)
    for n in NEW:
        samples=[r for k in bp.BANKS for r in doc['results'][n][k]]
        assert len(samples)==10
        summary=doc['summary'][n]
        assert summary['all']==bp.subtotals(samples) and summary['all']['channels']==5941728
        assert summary['dark_motion']==bp.subtotals(samples[8:])
        assert summary['common']==bp.subtotals(samples[:8])
        assert summary['common']['over_limit']==old[n]['over']
        for key in ('over_limit','rgb8_changed'):
            count=summary['dark_motion'][key]
            if count:bad[n]['dark_motion/'+key]=count
    return doc['summary']


def fixed(bad):
    import gapfit
    gapfit.verify(read('gapfit'))
    mat=read('material_gap')
    for f,h in mat['sha256'].items():
        p=D/'gapmodel.py' if f=='candidate/0/gapmodel.py' else D.parent/f
        assert sha(p)==h,f
    for part in ('test','fit'):
        old=read('stills_nullspace')[part]
        new=read('stills_gap')[part]
        for n,parent in zip(NEW,PARENTS,strict=True):assert new[n]==old[parent]
    old=read('material_nullspace')
    for target,v in mat['targets'].items():
        ref=old['targets'][target]
        for cur,prior in [(v['all'],ref['all'])]+[(r,ref['styles'][k]) for k,r in v['styles'].items()]:
            for n,r in cur['methods'].items():
                parent=PARENTS[NEW.index(n)] if n in NEW else n
                assert prior['methods'][parent]==r,(n,target)
    import gapenergy
    energy=read('energy_gap')
    gapenergy.verify(energy,read('energy_nullspace'))
    return jointaudit.pictures(PHASE,bad,energy)


def lines():
    import gaplines
    old,actual=read('lines_nullspace'),read('lines_gap')
    for n,parent in zip(NEW[:2],PARENTS[:2],strict=True):
        i,j=actual['names'].index(n),old['names'].index(parent)
        for section in ('groups','regions','terrain'):
            for key,row in old[section].items():
                for code in ('raw','fp16_rgb8'):
                    for tag in ('hue','empty'):
                        for k,v in row[code][tag].items():
                            a=actual[section][key][code][tag][k]
                            assert (a[i]==v[j] if isinstance(v,list) else a==v),(n,section,key,code,tag,k)
    return gaplines.verify()


def motion(bad):
    subprocess.run([sys.executable,'-B',D/'gaplong.py'],check=True,cwd=D,stdout=subprocess.PIPE)
    doc=read('long_gap')
    old=read('long_nullspace')
    totals={}
    for n in NEW:
        j=doc['names'].index(n)
        totals[n]={}
        for g,sub in doc['groups'].items():
            for k,r in sub.items():
                if r['worse'][j]:bad[n]['long/'+g+'/'+k]=r['worse'][j]
            count=sum(row[g]['new_over1'][j]for row in doc['cases'].values())
            if count:bad[n]['long/'+g+'/new']=count
            totals[n][g]=count
            if n in NEW[:2]:
                i=old['names'].index(PARENTS[NEW.index(n)])
                for k,r in sub.items():
                    assert r['mean'][j]==old['groups'][g][k]['mean'][i],(g,k,n)
    return totals


def glint_check(bad):
    import test_veil as exam
    import glint
    doc=read('glint')
    assert doc['scene']==glint.G.check() and doc['scene']['sha256']==glint.SCENE
    assert doc['sha256']==glint.sources()
    records={}
    for stream in glint.G.STREAMS:
        item=doc if stream=='event' else doc[stream]
        assert item['names']==glint.NAMES and item['names'][-4:]==NEW
        assert len(item['cases'])==32 and item['cases'].keys()==doc['cases'].keys()
        assert sum(v['frames']for v in item['cases'].values())==1584
        for code in glint.CODES:
            detail=records[stream+'/'+code]={}
            for region in next(iter(item['cases'].values()))[code]:
                rows=[v[code][region]for v in item['cases'].values()]
                if region in doc['scene']['counts']:
                    assert sum(r['n']for r in rows)==doc['scene']['counts'][region]
                metrics=detail[region]={}
                for field in ('mae','rgb','temporal','rg','bg','luma','trail','new_colour','new_step','new_area',
                              'growth','flip','change','delta','trail_rg','trail_bg'):
                    if field not in rows[0]:continue
                    if field=='delta':
                        means=np.average([r[field]for r in rows],axis=0,weights=[r['steps'] for r in rows]).tolist()
                    else:
                        means=exam.aggregate(item,code,region,field).tolist()
                    losses=exam.worse(item,code,region,field).tolist()
                    metrics[field]=dict(values=means,losses=losses)
                    for n in NEW:
                        i=glint.NAMES.index(n)
                        if losses[i]:bad[n]['glint/'+stream+'/'+code+'/'+region+'/'+field]=losses[i]
                        if n in NEW[:2]:
                            j=glint.NAMES.index(PARENTS[NEW.index(n)])
                            assert means[i]==means[j] and losses[i]==losses[j]
    return records


def probe(bad):
    import gapprobe as gp, test_gapprobe
    doc=read('gapprobe')
    test_gapprobe.verify(doc)
    assert doc['inputs']==gp.sources() and doc['centres']==32768
    assert doc['gaptrace']==gp.trace() and doc['bank_sha256']==gp.bank.PIN==gp.bank.digest(gp.bank.samples())
    assert doc['names']==list(gp.NAMES) and doc['names'][-4:]==NEW
    entries={}
    for case,levels in doc['ordinary']['results'].items():
        assert levels['100']['0']==levels['100']['1']
        assert list(levels)==[str(x)for x in gp.LEVELS]
        for level,slots in levels.items():
            for slot,row in slots.items():
                entries['ordinary/'+case+'/'+level+'/'+slot]=row
    for slot in ('0','1','phase_change'):entries['single/'+slot]=doc['single'][slot]
    for key,row in entries.items():
        assert row['all']['n']==32768*(1 if key.endswith('phase_change') else 6)
        for field in ('n','stable','rgb_stable','new','new_rgb_stable','raw_over','rounding_required'):
            np.testing.assert_array_equal(row['all'][field],np.add(row['dark'][field],row['rest'][field]))
        for n in NEW:
            count=row['all']['new'][doc['names'].index(n)]
            if count:bad[n]['probe/'+key]=count


def verify():
    rows,bad=scores()
    extra=dict(parity=numeric(bad),material=fixed(bad),parts=lines(),long=motion(bad),glint=glint_check(bad))
    probe(bad)
    together=read('all')+sum((read(k+'_summary')[2:]for k in ('joint','tonal','flow','band','nullspace')),[])+rows[2:]
    earlier={}
    for k in ('all','joint','tonal','flow','band','nullspace'):
        past=read(k+'_regressions')
        assert not past.keys() & earlier.keys()
        earlier.update(past)
    assert not bad.keys() & earlier.keys()
    assert len(together)==61 and len(earlier)==55 and set(earlier)|set(bad)=={r['name']for r in together[2:]}
    assert all(earlier.values()) and all(bad.values())
    write('gap_regressions',bad)
    write('gap_extra',extra)
    print('15 seri, 30 iş, 270 bozuk kopya reddedildi. 59 adayın her birinde kayıp var.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'nullaudit.py'],check=True,cwd=ROOT)
    verify()
    if '--require-clean' in sys.argv:
        sys.exit('Reddedildi. Görüntü kayıpları ve eksik donanım ölçümleri.')

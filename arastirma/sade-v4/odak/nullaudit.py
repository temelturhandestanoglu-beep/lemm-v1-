"""Series 14 replay including complementary training, line and motion diagnostics."""
import sys
import json
import subprocess
import numpy as np
from summary import D,E,ROOT,groups,read,write,replay,sha
import audit,jointaudit,bandaudit

PHASE='nullspace'
NEW=groups[PHASE][1].split()
SERIES=[*bandaudit.SERIES,PHASE]


def local(bad):
    import nullenergy,projectiontest,nullparts,nullgap
    nullenergy.verify(read('energy_nullspace'),read('energy_band'))
    doc=read('projectiontest')
    assert projectiontest.verify(doc)==doc['summary']
    mat=read('material_nullspace')
    for f,h in mat['sha256'].items():
        p=D/'nullmodel.py' if f=='candidate/0/nullmodel.py' else D.parent/f
        assert sha(p)==h,f
    for key,prior in read('material')['targets'].items():
        for n,row in prior['all']['methods'].items():assert mat['targets'][key]['all']['methods'][n]==row
    parts=read('nullparts')
    assert parts['sha256']['candidate']==sha(D/'nullparts.py')
    return dict(gap=nullgap.verify(),parts=nullparts.verify(parts,read('lines_nullspace')),
                material=jointaudit.pictures(PHASE,bad,read('energy_nullspace')))


def numerical(bad):
    import nullparity as npy
    import bandparity as bp
    doc=read('parity_nullspace')
    for key,h in npy.inputs().items():assert doc['sha256'][key]==h,key
    for k in bp.BANKS:assert doc['sha256'][k]==read('parity_band')['sha256'][k]
    old=jointaudit.numerical(PHASE,bad)
    for n in NEW:
        samples=[row for k in bp.BANKS for row in doc['results'][n][k]]
        assert len(samples)==10
        summary=doc['summary'][n]
        assert summary['all']==bp.subtotals(samples)
        assert summary['dark_motion']==bp.subtotals(samples[8:])
        assert summary['common']==bp.subtotals(samples[:8])
        assert summary['common']['over_limit']==old[n]['over']
        assert summary['all']['channels']==5941728
        for key in ('over_limit','rgb8_changed'):
            count=summary['dark_motion'][key]
            if count:bad[n]['dark_motion/'+key]=count
    return doc['summary']


def motion(bad):
    subprocess.run([sys.executable,'-B',D/'nulllong.py'],check=True,cwd=D,stdout=subprocess.PIPE)
    doc=read('long_nullspace')
    details={}
    for n in NEW:
        j=doc['names'].index(n)
        details[n]={}
        for g,sub in doc['groups'].items():
            for k,r in sub.items():
                if r['worse'][j]:bad[n]['long/'+g+'/'+k]=r['worse'][j]
            count=sum(row[g]['new_over1'][j]for row in doc['cases'].values())
            if count:bad[n]['long/'+g+'/new']=count
            if g in ('exact/stop','degraded/stop','exact/all','degraded/all'):
                details[n][g]=count
    return details


def veil_check(bad):
    import test_veil as exam
    import nullveil as v
    doc=read('nullveil')
    assert doc['names']==v.NAMES and doc['names'][-4:]==NEW
    assert doc['sha256']==v.sources() and doc['scene']==v.v.scene.check()
    old=v.reference()
    assert len(doc['cases'])==48 and doc['scene']['counts']['all']==798984
    records={}
    for label,item in [('on',doc),('off',doc['off'])]:
        assert list(item['cases'])==list(old['cases'])
        for name,row in item['cases'].items():v.check_prior(row,old['cases'][name])
        results=records[label]={}
        for code in v.v.CODES:
            data=results[code]={}
            for region in next(iter(item['cases'].values()))[code]:
                rows=[row[code][region]for row in item['cases'].values()]
                if region in doc['scene']['counts']:
                    assert sum(r['n']for r in rows)==doc['scene']['counts'][region]
                metrics=data[region]={}
                for field in ('mae','temporal','rg','bg','luma','trail','new_colour','new_area','new_step',
                              'growth','decay','flip','change'):
                    if field not in rows[0]:continue
                    values=exam.aggregate(item,code,region,field).tolist()
                    losses=exam.worse(item,code,region,field).tolist()
                    if field=='decay':
                        # A larger decrease alone does not indicate a regression.
                        metrics[field]=dict(values=values,larger=losses)
                        continue
                    metrics[field]=dict(values=values,losses=losses)
                    if label=='on':
                        for name in NEW:
                            j=v.NAMES.index(name)
                            if losses[j]:bad[name]['veil/'+code+'/'+region+'/'+field]=losses[j]
    return records


def probe(bad):
    import nullprobe as p
    doc=read('nullprobe')
    assert doc['inputs']==p.sources() and doc['bank_sha256']==p.bank.PIN==p.bank.digest(p.bank.samples())
    assert doc['centres']==32768 and doc['names'][-4:]==NEW
    assert set(doc['results'])==set(p.bank.CASES)
    for case,items in doc['results'].items():
        assert items['trust1_slot0']==items['trust1_slot1']
        assert len(items)==4
        for key,row in items.items():
            for k in ('n','stable','rgb_stable','new','new_rgb_stable','raw_over','rounding_required'):
                np.testing.assert_array_equal(row['all'][k],np.add(row['dark'][k],row['rest'][k]))
            assert row['all']['n']==32768*6
            for n in NEW:
                j=doc['names'].index(n)
                count=row['all']['new'][j]
                if count:bad[n]['probe/'+case+'/'+key]=count


def scores():
    m=json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(m['files'])==28 and all(v['negative']==9 for v in m['files'].values())
    assert audit.prune(m,PHASE)==read('band_motion')
    audit.extras[PHASE]='Duyarlılık'
    try:
        rows,bad=audit.detail(PHASE,m,collect_rejected=True)
    finally:
        del audit.extras[PHASE]
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    jointaudit.keep_extrema(m,bad)
    for k in ('dark','hue'):
        for name in NEW:
            for metric,item in m['steps'][k][name].items():
                if metric.endswith('decay'):continue  # retained in the full motion record
                if item['worse']:bad[name]['steps/'+k+'/'+metric]=item['worse']
    write('nullspace_summary',rows)
    (E/'nullspace_motion.json').write_text(json.dumps(m,allow_nan=False,separators=(',',':'))+'\n')
    return rows,bad


def verify():
    import nulllight
    rows,bad=scores()
    assert nulllight.run()==read("nulllight")
    extra=dict(parity=numerical(bad),long=motion(bad),veil=veil_check(bad),**local(bad))
    probe(bad)
    for k in ('all','joint','tonal','flow','band'):
        assert not bad.keys() & read(k+'_regressions').keys()
        bad={**read(k+'_regressions'),**bad}
    data=read('all')+sum((read(k+'_summary')[2:]for k in ('joint','tonal','flow','band')),[])+rows[2:]
    assert len(data)==57 and len(bad)==55 and set(bad)=={r['name']for r in data[2:]}
    assert all(bad.values())
    write('nullspace_regressions',{k:bad[k]for k in NEW})
    write('nullspace_extra',extra)
    print('14 seri, 28 iş kaydı, 252 bozuk kopya reddedildi. 55 adayda gerileme.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'bandaudit.py'],check=True,cwd=ROOT)
    verify()
    if '--require-clean' in sys.argv:
        sys.exit('Reddedildi. Görüntü kayıpları, sayısal hatalar ve eksik RX 9070 XT doğrulaması.')

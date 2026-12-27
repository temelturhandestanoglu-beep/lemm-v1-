"""Recheck all earlier results and keep the new failures with their exact context."""
import sys
import json
import subprocess
from summary import D,E,ROOT,groups,read,write,replay,sha
import audit
import jointaudit
import flowaudit

NEW=groups['band'][1].split()
SERIES=[*flowaudit.SERIES,'band']


def local(bad):
    import bandenergy,bandsteps,bandphase
    bandenergy.verify(read('energy_band'),read('energy_flow'))
    s=read('bandsteps')
    bandsteps.verify(s)
    bandphase.verify(read('bandphase'))
    c=read('calibration')
    assert c['phase']==0 and c['pixels']==1119744
    for k,h in c['sources'].items():assert sha(D/k)==h
    mat=read('material_band')
    for f,h in mat['sha256'].items():
        p=D/'bandmodel.py' if f=='candidate/0/bandmodel.py' else D.parent/f
        assert sha(p)==h,f
    for key,prior in read('material')['targets'].items():
        for n,row in prior['all']['methods'].items():assert mat['targets'][key]['all']['methods'][n]==row
    for name in NEW:
        j=s['names'].index(name)
        for tag,row in s['groups'].items():
            if row['new'][j]:bad[name]['one_code/'+tag]=row['new'][j]
    return jointaudit.pictures('band',bad,read('energy_band'))


def numerical(bad):
    import bandparity as bp
    doc=read('parity_band')
    for key,h in bp.inputs().items():assert doc['sha256'][key]==h,key
    assert doc['sha256']['dark_motion']==bp.DARK_HASH
    p=read('precision_band')
    assert p['index']==72558 and p['sha256']['test']==sha(D/'bandprecision.py')
    assert p['sha256']['parity_band']==sha(E/'parity_band.json')
    assert p['sha256']['candidate_inputs']==bp.inputs()
    order=read('order_band')
    assert order['sha256']['test']==sha(D/'bandorder.py')
    assert order['sha256']['bandprecision']==p['sha256']['test']
    assert order['sha256']['parity_band']==p['sha256']['parity_band']
    assert all(order['sha256']['inputs'][k]==h for k,h in bp.inputs().items())
    old=jointaudit.numerical('band',bad)
    for n in NEW:
        table=doc['results'][n]
        samples=[row for k in bp.BANKS for row in table[k]]
        assert len(samples)==10
        summary=doc['summary'][n]
        assert summary['all']==bp.subtotals(samples)
        assert summary['dark_motion']==bp.subtotals(samples[8:])
        assert summary['common']==bp.subtotals(samples[:8])
        assert summary['common']['over_limit']==old[n]['over']
        assert summary['all']['channels']==5941728
        assert summary['all']['over_limit']==(12 if n=='ellipse' else 0)
        for key in ('over_limit','rgb8_changed'):
            count=summary['dark_motion'][key]
            if count:bad[n]['dark_motion/'+key]=count
        for mode in ('original','paired','balanced'):
            for label,score in order['summary'][n][mode].items():
                orig=order['summary'][n]['original'][label]
                for col,k in [('rgb8','rgb8'),('over','over_limit')]:
                    assert score[k]==orig[k]+score[col+'_new']-score[col+'_fixed']
    return doc['summary']


def motion(bad):
    # Isolate the camera harness's historical quiet.py from the quiet package.
    subprocess.run([sys.executable,'-B',D/'bandlong.py'],check=True,cwd=D,stdout=subprocess.PIPE)
    doc=read('long_band')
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
    import veil as v
    import test_veil as exam
    doc=read('veil')
    assert doc['names']==v.NAMES and doc['names'][-4:]==NEW
    assert doc['sha256']==v.sources() and doc['scene']==v.scene.check()
    assert len(doc['cases'])==48 and doc['scene']['counts']['all']==798984
    assert all(s in (D/'VEIL.md').read_text()for s in exam.report(doc))
    results={}
    for code in v.CODES:
        data=results[code]={}
        for region,size in doc['scene']['counts'].items():
            rows=[row[code][region]for row in doc['cases'].values()]
            assert sum(r['n'] for r in rows)==size
            metrics=data[region]={}
            for field in ('mae','temporal','rg','bg','luma','trail','new_colour','new_area','new_step'):
                if field not in rows[0]:continue
                values=exam.aggregate(doc,code,region,field).tolist()
                losses=exam.worse(doc,code,region,field).tolist()
                metrics[field]=dict(values=values,losses=losses)
                for name in NEW:
                    j=v.NAMES.index(name)
                    if losses[j]:bad[name]['veil/'+code+'/'+region+'/'+field]=losses[j]
    return results


def scores():
    m=json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(m['files'])==26 and all(v['negative']==9 for v in m['files'].values())
    assert audit.prune(m,'band')==read('flow_motion')
    audit.extras['band']='Bant'
    try:
        rows,bad=audit.detail('band',m,collect_rejected=True)
    finally:
        del audit.extras['band']
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    jointaudit.keep_extrema(m,bad)
    write('band_summary',rows)
    (E/'band_motion.json').write_text(json.dumps(m,allow_nan=False,separators=(',',':'))+'\n')
    return rows,bad


def verify():
    rows,bad=scores()
    import bandtail
    assert bandtail.run()==read('bandtail')
    steps=read('band_motion')['steps']
    for k in ('dark','hue'):
        for name in NEW:
            for m,item in steps[k][name].items():
                if item['worse']:bad[name]['steps/'+k+'/'+m]=item['worse']
    extra=dict(parity=numerical(bad),long=motion(bad),veil=veil_check(bad),material=local(bad))
    for k in ('all','joint','tonal','flow'):
        assert not bad.keys() & read(k+'_regressions').keys()
        bad={**read(k+'_regressions'),**bad}
    data=read('all')+sum((read(k+'_summary')[2:]for k in ('joint','tonal','flow')),[])+rows[2:]
    assert len(data)==53 and len(bad)==51 and set(bad)=={r['name']for r in data[2:]}
    assert all(bad.values())
    write('band_regressions',{k:bad[k]for k in NEW})
    write('band_extra',extra)
    print('13 seri, 26 iş kaydı, 234 bozuk kopya reddedildi. 51 adayda gerileme.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'flowaudit.py'],check=True,cwd=ROOT)
    verify()
    if '--require-clean' in sys.argv:
        sys.exit('Reddedildi. Görüntü kayıpları, sayısal hatalar ve eksik RX 9070 XT doğrulaması.')

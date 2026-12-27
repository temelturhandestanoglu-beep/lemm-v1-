"""Compare all eleven series. Numerical failures are mandatory rejections."""
import json
import subprocess
import sys
from pathlib import Path

import audit
import jointaudit
from summary import D,E,ROOT,groups,read,replay,sha,write

NEW = groups['tonal'][1].split()
SERIES = jointaudit.SERIES+['tonal']


def main_scores():
    motion = json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(motion['files'])==22 and all(f['negative']==9 for f in motion['files'].values())
    assert audit.prune(motion,'tonal')==read('joint_motion')
    audit.extras['tonal']='Renk tepkisi'
    try:
        # The strict entry point must still stop at the first rejected method.
        try:
            audit.detail('tonal',motion)
        except AssertionError as exc:
            assert str(exc)=='vellum CPU/Vulkan parity rejected'
        else:
            raise AssertionError('Unexpected numeric pass')
        rows,bad = audit.detail('tonal',motion,collect_rejected=True)
    finally:
        del audit.extras['tonal']
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    assert bad['vellum']['parity/slots/over_limit']==15
    assert bad['agate']['parity/slots/over_limit']==2
    jointaudit.keep_extrema(motion,bad)
    write('tonal_summary',rows)
    (E/'tonal_motion.json').write_text(json.dumps(motion,separators=(',',':'),allow_nan=False)+'\n')
    return rows,bad


def unseen(bad):
    import unseen_report
    doc = read('unseen')
    assert unseen_report.audit(doc)
    return measure_unseen(doc,bad)


def measure_unseen(doc,bad):
    import unseen_report
    out = {}
    methods = doc['names']
    groups = [row for key,row in doc['groups'].items() if key.startswith('fp16_rgb8/')]
    assert len(groups)==10
    for i,name in enumerate(methods):
        def weighted(kind,scope,metric='mae'):
            rows = [r[kind][scope] for r in groups]
            weight = 'steps' if metric=='delta' else 'n'
            return sum(r[weight]*r[metric][i] for r in rows)/sum(r[weight] for r in rows)
        t = out[name] = dict(rgb=weighted('target','all'),delta=weighted('target','all','delta'),
            stopped=weighted('target','stopped'),first=weighted('paired','age0'),
            second=weighted('paired','age1'),partial=weighted('target','partial_stop'))
        for key in ('new_area','new_colour','new_step'):
            t[key] = sum(r['paired']['all'][key][i] for r in groups)
        losses = {}
        for field,scope in [('target','all'),('target','stopped'),('target','centre'),('paired','age0')]:
            for metric in (('mae','delta') if scope=='all' else ('mae',)):
                vals=[r['summary'][field][scope][metric] for r in doc['cases'].values()]
                losses[scope+'_'+metric] = sum(bool(v[i]>v[0]+unseen_report.u.EPS) for v in vals)
        candidate = name.removeprefix('centre_')
        if candidate in bad:
            for field,v in {**losses,**{k:v for k,v in t.items() if k.startswith('new_')}}.items():
                if v:bad[candidate]['unseen/'+name+'/'+field]=v
        t['losses']=losses
        for kind in ('pixel','patch'):
            point = max([r['target']['all'][kind+'_growth'][i] for r in groups],key=lambda x:x[0])
            d,ref,y,j,frame,x1,y1 = point
            t[kind] = dict(case=list(doc['cases'])[j],frame=frame,x=x1,y=y1,ref=ref,observed=y,increase=d)
    return out


def verify_source():
    import tonalenergy,tonalparity,synced
    diagnostic = read('synced')
    assert diagnostic['sha256']==synced.sources()
    assert diagnostic['frames']==4720 and len(diagnostic['cases'])==120
    assert diagnostic['names']==read('unseen')['names'][:10]
    assert diagnostic['groups']['raw/rgb/all']['n']==725040
    for row in diagnostic['groups'].values():
        for k in range(10):
            assert abs(row['positive'][k]+row['negative'][k]-row['cross'][k])<1e-9
            assert abs(row['E2'][k]-row['S2'][k]-row['H2'][k]-row['cross'][k])<1e-9
            assert abs(row['E2'][k]-row['S2'][k]-row['net'][k])<1e-9
    p = read('parity_tonal')['sha256']
    for key,value in tonalparity.inputs().items():assert p[key]==value,key
    diagnostic = read('tonalarithmetic')
    assert diagnostic['sha256']['test']==sha(D/'tonalarithmetic.py')
    assert diagnostic['sha256']['original']==sha(E/'parity_tonal.json')
    for metric,counts in [('over_limit',[65,1,2]),('rgb8_changed',[8,1,1])]:
        assert [sum(x[metric] for x in r.values()) for r in diagnostic['summary'].values()]==counts
    tonalenergy.verify(read('energy_tonal'))
    for name in ('tonalanchor','tonalstudy','tonalbound','tonalfit','tonalmoments'):
        doc = read(name)
        for k,v in doc['inputs'].items():
            path = D.parent if name=='tonalmoments' else D
            assert sha(path/k)==v,(name,k)
    base,extra = read('material'),read('material_tonal')
    for k,v in extra['sha256'].items():
        p = D/'tonalmodel.py' if k=='candidate/0/tonalmodel.py' else D.parent/k
        assert sha(p)==v,k
    for target,ref in base['targets'].items():
        cur = extra['targets'][target]
        for a,b in [(ref['all'],cur['all'])]+[(r,cur['styles'][k])for k,r in ref['styles'].items()]:
            for n,v in a['methods'].items():assert b['methods'][n]==v


def verify():
    verify_source()
    rows,bad = main_scores()
    numeric = jointaudit.numerical('tonal',bad)
    assert [v['over'] for v in numeric.values()]==[0,0,57,8]
    extra = dict(parity=numeric,unseen=unseen(bad),material=jointaudit.pictures('tonal',bad,read('energy_tonal')))
    assert all(bad.values())
    write('tonal_extra',extra)
    write('tonal_regressions',bad)
    items = read('all')+read('joint_summary')[2:]+rows[2:]
    failures = {**read('all_regressions'),**read('joint_regressions'),**bad}
    assert len(items)==45 and {r['name'] for r in items[2:]}==failures.keys()
    assert all(failures.values())
    print('11 seri, 43 aday, 22 kayıt, 198 bozuk kopya reddedildi. Tüm adaylarda gerileme.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'jointaudit.py'],check=True,cwd=ROOT)
    verify()
    if '--require-clean' in sys.argv:sys.exit('Reddedildi. Kalite, sayısal eşleşme ve gerçek donanım doğrulaması tamamlanmadı.')

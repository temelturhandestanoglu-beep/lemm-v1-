"""Verify the previous nine series and extend the exact same comparisons to Jointfit."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import audit
from summary import D,E,ROOT,groups,phases,read,replay,sha,write

NEW = groups['jointfit'][1].split()
SERIES = phases+list(audit.extras)+['jointfit']


def keep_extrema(motion,bad):
    for scene,methods in motion['scores'].items():
        for name,losses in bad.items():
            for key,metric in methods[name].items():
                if 'V3' in metric and metric['V3']['worse']:
                    losses[scene+'/'+key]=metric['V3']['worse']


def main_scores():
    raw = json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(raw['files'])==20 and all(f['negative']==9 for f in raw['files'].values())
    assert audit.prune(raw,'jointfit')==read('all_motion')
    audit.extras['jointfit']='Merkez'
    try:
        rows,bad = audit.detail('jointfit',raw)
    finally:
        del audit.extras['jointfit']
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    keep_extrema(raw,bad)
    write('joint_summary',rows)
    (E/'joint_motion.json').write_text(json.dumps(raw,separators=(',',':'),allow_nan=False)+'\n')
    return rows,bad


def verify_files():
    for label in ('energy','frontier','material','material_jointfit'):
        for k,v in read(label)['sha256'].items():
            p = D/'jointmodel.py' if k=='candidate/0/jointmodel.py' else D.parent/k
            assert sha(p)==v,(label,k)
    for key,path in [('jointmoments',D.parent),('jointweights',D),('contact',D)]:
        for k,v in read(key)['inputs'].items():assert sha(path/k)==v,(key,k)
    m0,m = read('material'),read('material_jointfit')
    for goal,ref in m0['targets'].items():
        r = m['targets'][goal]
        for a,b in [(ref['all'],r['all'])]+[(item,r['styles'][k])for k,item in ref['styles'].items()]:
            for k,v in a['methods'].items():assert b['methods'][k]==v
    assert read('contact')['frames']==1728
    assert read('stills_jointfit')['test']['V3']['N3']==read('stills')['test']['V3']['N3']


def numerical(key,bad):
    doc = read('parity_'+key)
    assert doc['limit_rgb8']==.0001
    out = {}
    bank_names = ('slots','measured','independent_raw','disabled')
    assert len({doc['sha256'][k] for k in bank_names})==4
    for bank in bank_names:assert doc['sha256'][bank]==read('parity_jointfit')['sha256'][bank]
    for name,r in doc['results'].items():
        rows = [s for bank in bank_names for s in r[bank]]
        assert len(rows)==8 and sum(s['channels'] for s in rows)==5351904
        assert all((s['max_rgb8']>doc['limit_rgb8'])==(s['over_limit']>0) for s in rows)
        out[name] = dict(maximum=max(s['max_rgb8'] for s in rows),
                         over=sum(s['over_limit'] for s in rows),
                         rounded=sum(s['fp16']['rounded_rgb8_changed'] for s in rows))
        for k in ('over','rounded'):
            if out[name][k]:bad[name]['numeric/all/'+k]=out[name][k]
    return out


def pictures(key,bad,energy):
    mat = read('material_'+key)['targets']
    out = {}
    for n in groups[key][1].split():
        record = {}
        for split in ('fit','test'):
            rec = energy[split]['all']['methods'][n]
            past = read('stills_'+key)[split][n]
            for k in ('N1','N3'):assert abs(rec[k]-past[k])<1e-10
            for k in ('X','Q'):
                count = rec['paired'][k]['lower']
                if count:bad[n][split+'/'+k+'_lower']=count
            for k,passed in rec['training_bounds'].items() if split=='fit' else ():
                if not passed:bad[n]['fit/limited/'+k]=1
        for k in ('N1','N3'):
            field = mat[k]['all']['methods'][n]
            assert abs(field['rgb']-rec[k])<1e-10
            record[k]=field
            for label,r in field['paired'].items():
                if r['worse']:bad[n]['material/'+k+'/'+label]=r['worse']
            if field['introduced']:bad[n]['material/'+k+'/introduced']=field['introduced']
        out[n] = record
    return out


def phenomena(bad):
    import jointdiag,jointlong,surface_check
    on,off = jointdiag.verify(read('diagonal_jointfit'))
    audit.diagonal_metrics(bad,on)
    data = read('long_jointfit')
    check = data.pop('joint_check')
    assert jointlong.canonical(jointlong.audit(data))==jointlong.canonical(check)
    long = {}
    for name in NEW:
        j = data['names'].index(name)
        long[name] = {}
        for key,values in data['groups'].items():
            for metric,r in values.items():
                if r['worse'][j]:bad[name]['long/'+key+'/'+metric]=r['worse'][j]
            if key in ('exact/stop','degraded/stop','exact/all','degraded/all'):
                long[name][key] = sum(case[key]['new_over1'][j] for case in data['cases'].values())
                if long[name][key]:bad[name]['long/'+key+'/new']=long[name][key]
    record = {}
    subprocess.run([sys.executable,'-B',D/'surface_check.py'],check=True)
    for key in ('surface_jointfit','surface_change'):
        doc = read(key)
        assert doc['frames']==8360 and doc['names'][5:]==NEW
        values,counts = surface_check.totals(doc)
        result = record[key] = {}
        for i,name in enumerate(doc['names']):
            col = dict(zip(('rgb','delta','stop_delta','first','rg','bg','luma','colour_loss','inside',
                            'outside','contrast_loss'),values[i].tolist(),strict=True))
            col.update(zip(('new_area','new_step','new_colour'),counts[i].tolist(),strict=True))
            result[name] = col
            if name in NEW:
                for metric,x in col.items():
                    if x>result['V3'][metric]:bad[name][key+'/'+metric]=x
    return dict(surface=record,long=long,diagonal=on,without_centre=off)


def verify():
    verify_files()
    rows,bad = main_scores()
    extra = phenomena(bad)
    extra['parity'] = numerical('jointfit',bad)
    extra['material'] = pictures('jointfit',bad,read('energy'))
    assert list(bad)==NEW and all(bad.values())
    assert all(v['over']==0 for v in extra['parity'].values())
    write('joint_extra',extra)
    write('joint_regressions',bad)
    return rows,bad


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run(['sha256sum','-c','arastirma/sade-v4/v3.sha256'],check=True,cwd=ROOT)
    audit.run()
    rows,bad = verify()
    print('Merkez · 20 kabul edilen iş kaydı, 39 adayda gerileme, V3 korunuyor.')
    if '--require-clean' in sys.argv:sys.exit('Ölçülen kayıplar ve eksik RX 9070 XT doğrulaması.')

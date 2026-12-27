"""All Flow tests are independent gates. A clean archive is not product acceptance."""
import json
import subprocess
import sys
import audit
import jointaudit
import tonalaudit
from summary import D,E,ROOT,groups,read,replay,write,sha

NEW = groups['flow'][1].split()
SERIES = [*tonalaudit.SERIES,'flow']


def sources():
    import flowparity,flowenergy,transfercv
    p = read('parity_flow')
    for key,h in flowparity.inputs().items():assert p['sha256'][key]==h,key
    for name in ('transportfit','agreementfit'):
        doc = read(name)
        assert doc['tiles']==96 and doc['phase']==0 and doc['requirements']==[7.46,14.03,1.94]
        for f,h in doc['inputs'].items():assert sha(D/f)==h
    transfercv.check(read('transfercv'))
    flowenergy.verify(read('energy_flow'),read('energy_tonal'))
    m=read('material_flow')
    for f,h in m['sha256'].items():
        source=D/'flowmodel.py' if f=='candidate/0/flowmodel.py' else D.parent/f
        assert sha(source)==h,f
    for goal,prior in read('material')['targets'].items():
        for n,item in prior['all']['methods'].items():
            assert m['targets'][goal]['all']['methods'][n]==item


def repeat(bad):
    import flowrepeat
    old,control=flowrepeat.read_refs()
    doc=read('flowrepeat')
    assert doc['sha256']==flowrepeat.sources(doc['dependencies'])
    assert doc['geometry']==old['geometry'] and doc['frames']==old['frames']==4720
    assert doc['names']==flowrepeat.NAMES and doc['synced_names']==flowrepeat.BASE
    assert doc['reproduced']==dict(unseen=old['names'],synced=control['names'],cases=120,
                                    groups=20,synced_groups=88)
    assert list(doc['cases'])==list(old['cases'])
    for key,row in doc['cases'].items():
        r=old['cases'][key]
        assert row['inputs']==r['inputs'] and row['old_outputs']==r['outputs'] and row['frames']==r['frames']
    for tag,group in doc['synced'].items():
        assert group['n']==control['groups'][tag]['n']
        for k in group:
            if k!='n':assert group[k][0]==control['groups'][tag][k][0]
        for i,n in enumerate(doc['synced_names']):
            assert abs(group['E2'][i]-group['S2'][i]-group['H2'][i]-group['cross'][i])<1.e-9
            if i:
                for measure in ('S2','H2','E2','E_abs'):
                    if group[measure][i]>group[measure][0]+1.e-10:
                        bad[n]['synced/'+tag+'/'+measure]=group[measure][i]-group[measure][0]
    return tonalaudit.measure_unseen(doc,bad)


def new_exam(bad):
    import lattice,lattice_end,lattice_terms
    data=read('lattice')
    lattice.verify(data)
    assert lattice.scene.check()==data['bank']
    from contextlib import redirect_stdout
    from io import StringIO
    with redirect_stdout(StringIO()):
        assert lattice_end.run()==read('lattice_end')
        assert lattice_terms.measure()==read('lattice_terms')
    assert data['groups']['fp16_rgb8/end']['mae_losses'][-4:]==[72]*4
    for name in NEW:
        i=data['names'].index(name)
        for stage,group in data['groups'].items():
            for metric in ('mae_losses','dt_losses','new'):
                if group[metric][i]:bad[name]['lattice/'+stage+'/'+metric]=group[metric][i]
    return data['groups']['fp16_rgb8/all']


def scores():
    m=json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(m['files'])==24 and all(x['negative']==9 for x in m['files'].values())
    assert audit.prune(m,'flow')==read('tonal_motion')
    audit.extras['flow']='Yerel kestirim'
    try:
        rows,bad=audit.detail('flow',m)
    finally:
        del audit.extras['flow']
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    jointaudit.keep_extrema(m,bad)
    write('flow_summary',rows)
    (E/'flow_motion.json').write_text(json.dumps(m,allow_nan=False,separators=(',',':'))+'\n')
    return rows,bad


def verify():
    sources()
    rows,bad=scores()
    extra=dict(parity=jointaudit.numerical('flow',bad),repeat=repeat(bad),lattice=new_exam(bad),
               material=jointaudit.pictures('flow',bad,read('energy_flow')))
    assert all(v['over']==0 and v['rounded']==0 for v in extra['parity'].values())
    assert all(bad.values())
    allbad={**read('all_regressions'),**read('joint_regressions'),**read('tonal_regressions'),**bad}
    data=read('all')+read('joint_summary')[2:]+read('tonal_summary')[2:]+rows[2:]
    assert len(data)==49 and len(allbad)==47 and set(allbad)=={r['name'] for r in data[2:]}
    assert all(allbad.values())
    write('flow_regressions',bad)
    write('flow_extra',extra)
    print('12 seri, 24 iş kaydı, 216 bozuk kopya reddedildi. 47 adayda gerileme.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'tonalaudit.py'],check=True,cwd=ROOT)
    verify()
    if '--require-clean' in sys.argv:
        sys.exit('Reddedildi. Görüntü kayıpları ve eksik RX 9070 XT oyun doğrulaması.')

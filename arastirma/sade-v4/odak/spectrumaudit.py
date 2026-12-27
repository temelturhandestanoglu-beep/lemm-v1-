"""Recompute or verify the paired evidence, including every earlier V3 control."""
import json,sys,subprocess
import numpy as np
from summary import D,E,ROOT,read,write,groups,sha,replay
import audit,jointaudit,gapaudit

PHASE='spectrum'
NEW=groups[PHASE][1].split()
SERIES=[*gapaudit.SERIES,PHASE]
PAIRS=(('prizm','iris'),('amber','topaz'))


def scores():
    import spectrumlight
    m=json.loads(json.dumps(replay(SERIES),allow_nan=False))
    assert len(m['files'])==32 and all(v['negative']==9 for v in m['files'].values())
    assert audit.prune(m,PHASE)==read('gap_motion')
    audit.extras[PHASE]='Kanal kontrastı'
    try:rows,bad=audit.detail(PHASE,m,collect_rejected=True)
    finally:del audit.extras[PHASE]
    assert rows[:2]==read('all')[:2] and list(bad)==NEW
    jointaudit.keep_extrema(m,bad)
    for n in NEW:
        for g in ('dark','hue'):
            for k,v in m['steps'][g][n].items():
                if not k.endswith('decay') and v['worse']:bad[n]['steps/'+g+'/'+k]=v['worse']
    light=spectrumlight.run(m)
    write('spectrum_summary',rows)
    (E/'spectrum_motion.json').write_text(json.dumps(m,allow_nan=False,separators=(',',':'))+'\n')
    write('spectrumlight',light)
    return rows,bad


def numeric(bad):
    import test_spectrumparity as test
    assert sha(D/'rgbprojection.py')=='f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc'
    doc=read('parity_spectrum')
    test.verify(doc)
    old=jointaudit.numerical(PHASE,bad)
    cost=read('cost-spectrum')
    for n in NEW:
        assert doc['results'][n]['clean']==cost[n]['source']
        a=doc['summary'][n]
        assert a['common']['over_limit']==old[n]['over']
        for part in ('dark_motion','edge_gap'):
            for key in ('over_limit','rgb8_changed'):
                if a[part][key]:bad[n]['parity/'+part+'/'+key]=a[part][key]
    return doc['summary']


def fixed(bad):
    import spectrumenergy,spectrumfit
    spectrumfit.verify(read('spectrumfit'))
    mat=read('material_spectrum')
    for f,h in mat['sha256'].items():
        p=D/'spectrummodel.py' if f=='candidate/0/spectrummodel.py' else D.parent/f
        assert sha(p)==h,f
    energy=read('energy_spectrum')
    spectrumenergy.verify(energy,read('energy_gap'))
    stills=read('stills_spectrum')
    for part in ('test','fit'):
        for a,b in PAIRS:assert stills[part][a]==stills[part][b]
        for n in NEW:
            for k in ('N1','N3'):
                row=energy[part]['all']['comparison'][n]['vs']['V3'][k]
                if row['worse']:bad[n][part+'/target/'+k]=row['worse']
            for k,v in energy[part]['relative_passes'][n].items():
                if v<9:bad[n][part+'/style/'+k]=9-v
    for target,v in mat['targets'].items():
        before=read('material_gap')['targets'][target]
        for now,old in [(v['all'],before['all'])]+[(r,before['styles'][k])for k,r in v['styles'].items()]:
            for a,b in PAIRS:assert now['methods'][a]==now['methods'][b]
            for n in ('V3','shield'):
                if n in old['methods']:assert old['methods'][n]==now['methods'][n]
    return jointaudit.pictures(PHASE,bad,energy)


def long_run(bad):
    import spectrumlong
    data=spectrumlong.check()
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
    import spectrumglint as gl
    import test_chase as ch
    import test_veil as ref
    glint=read('glint_spectrum')
    gl.check(glint,read('glint'))
    chase=read('chase')
    assert chase['scene']==ch.G.check() and chase['sha256']==ch.c.sources()
    records={}
    for label,doc,streams,frames in (('chase',chase,ch.G.STREAMS,1152),('glint',glint,gl.G.STREAMS,1584)):
        for stream in streams:
            data=doc if stream=='event' else doc[stream]
            assert len(data['cases'])==32 and data['names'][-4:]==NEW
            assert sum(t['frames']for t in data['cases'].values())==frames
            for code in gl.CODES:
                section=records[label+'/'+stream+'/'+code]={}
                for zone,first in next(iter(data['cases'].values()))[code].items():
                    fields=section[zone]={}
                    rows=[case[code][zone]for case in data['cases'].values()]
                    if zone in doc['scene']['counts']:
                        assert sum(r['n'] for r in rows)==doc['scene']['counts'][zone]
                    for k,v in first.items():
                        if not isinstance(v,list):continue
                        if k=='delta':
                            avg=np.average([r[k]for r in rows],weights=[r['steps']for r in rows],axis=0)
                        else:
                            avg=ch.aggregate(data,code,zone,k)
                        losses=ref.worse(data,code,zone,k)
                        assert len(avg)==len(data['names']) and np.isfinite(avg).all()
                        fields[k]=dict(values=avg.tolist(),losses=losses.tolist())
                        # Absolute output detail is descriptive. Both loss and excess are checked separately.
                        if k=='output_detail':continue
                        for n,t in zip(NEW,losses[-4:],strict=True):
                            if t:bad[n]['/'.join((label,stream,code,zone,k))]=int(t)
    return records


def probes(bad):
    import spectrumprobe as pp
    for key,row in pp.check(read('spectrumprobe')).items():
        for n,j in zip(NEW,row['all']['new'][-4:],strict=True):
            if j:bad[n]['probe/'+key]=j
    # Run the quantisation analysis in a separate process because the old line
    # harness imports its own modules with the same names as the current suite.
    subprocess.run([sys.executable,'-B',D/'spectrumround.py'],check=True,cwd=D)


def verify():
    rows,bad=scores()
    detail=dict(parity=numeric(bad),material=fixed(bad),long=long_run(bad),scenes=sequences(bad))
    probes(bad)
    past=('all','joint','tonal','flow','band','nullspace','gap')
    earlier={}
    together=read('all')
    for k in past:
        losses=read(k+'_regressions')
        assert not earlier.keys()&losses.keys()
        earlier.update(losses)
        if k!='all':together.extend(read(k+'_summary')[2:])
    together+=rows[2:]
    assert all(earlier.values()) and len(earlier)==59 and len(together)==65
    assert not bad.keys()&earlier.keys() and set(earlier)|set(bad)=={r['name']for r in together[2:]}
    write('spectrum_regressions',bad)
    write('spectrum_extra',detail)
    print('16 seri, 32 iş, 288 bozuk kayıt reddedildi. Kayıp içeren yeni aday sayısı',sum(map(bool,bad.values())))
    return bad


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    subprocess.run([sys.executable,'-B',D/'gapaudit.py'],check=True,cwd=ROOT)
    bad=verify()
    if '--require-clean' in sys.argv:
        if all(bad.values()):sys.exit('Reddedildi. Dört yeni adayın her birinde doğrulanmış görüntü kayıpları var.')
        sys.exit('Hareketli NVIDIA ve gerçek donanım ölçümleri eksik.')

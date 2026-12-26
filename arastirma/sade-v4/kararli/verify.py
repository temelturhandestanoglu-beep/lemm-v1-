"""Integrity of recorded results. A failed candidate belongs in a valid report."""
import tempfile,math,json,hashlib,sys
from pathlib import Path
from statistics import mean
import records as r
from results import load,report
from predict import check
D=r.D
keys=['V3','balance',*[m for row in r.variants.values() for m in row]]
def bad_data():
    path=D/'evidence/gate-base.txt'
    source=path.read_text().splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/path.name
        f.write_text(path.read_text())
        r.read('gate','base',tmp)
        def bad(data):
            f.write_text('\n'.join(data)+'\n')
            try:r.read('gate','base',tmp)
            except (AssertionError,ValueError,KeyError):return
            raise AssertionError('corrupted evidence passed')
        bad(source[:-1]);bad(source+source[-1:])
        for txt,n,x in [('RROW flat walk30 ramp',4,'1'),('RROW flat walk30 ramp',10,'1.875'),
                ('AAGE flat walk60 V3',4,'nan'),('AROW tint walk60 ramp',6,'1'),
                ('AROW flat walk30 wide',8,'11'),('ILOCK 1',3,'1'),('ALOCK 2',5,'1'),
                ('AROW colour rise V3',9,'0.99'),('RROW dark rise balance',4,'inf'),('KROW 0 30 V3',7,'1.35'),
                ('PROW 0.125 balance',5,'1.0'),('IROW V3 spill',6,'1.3'),('ADONE',1,'2879')]:
            lines=source[:]
            i=next(j for j,v in enumerate(lines) if v.startswith(txt+' '))
            p=lines[i].split();assert p[n]!=x;p[n]=x;lines[i]=' '.join(p)
            bad(lines)
        print('rejected 15 corrupt records')
def cpu():
    vals={k:load(k) for k in ['balance_ablation','flicker','colour_stress','noise','images','continuous','realtex','prediction','cost']}
    for k,v in vals.items():json.dumps(v,allow_nan=False)
    hashes=vals['cost']
    assert set(hashes)=={n.lower() for n in keys}
    for m,obj in hashes.items():
        for mode in ['base','perf']:
            for var in ('image_reads','image_writes','barriers'):assert obj[mode][var]==hashes['v3'][mode][var]
        if m not in ('v3','balance'):assert obj['clean_checked'] and obj['fault_checked']
        if m in ('v3','balance'):
            before=json.loads((D.parent/'denge/evidence/cost.json').read_text())[m]
            assert obj['source']==before['source'] and obj['perf']==before['perf']
    full=vals['continuous']
    assert full['methods']==keys and len(full['results'])==4 and full['length']==4096
    for result in full['results'].values():
        assert sum(o['n'] for k,o in result.items() if not k.endswith(('_halo','_affected')))==4093
    for met,values in full['mean'].items():
        assert len(values)==len(keys)
        for j,v in enumerate(values):
            assert abs(v-mean(o[met]['rms'][j] for o in full['results'].values()))<1e-10
    for case,n in [('flicker',1584),('colour_stress',1824),('noise',1440),('realtex',6720)]:
        res=vals[case]
        assert res['counts']['steps']==n and [k for k in res['names'] if k!='weave']==keys
        if case in ('realtex','flicker'):
            ref=json.loads((D.parent/('denge/evidence/'+case+'.json')).read_text())
            if case=='realtex':assert res['coords']==ref['coords'] and res['inputs']==ref['inputs']
            for name in r.controls:
                j=res['names'].index(name);k=ref['names'].index(name)
                for label,current in res['mean'].items():
                    a,b=current,ref['mean'][label]
                    if case=='flicker':
                        obj='three' if 'three' in a else 'paired'
                        a,b=a[obj],b[obj]
                    for m in ['step','level','away','rounded_away','last']:
                        assert abs(a[m][j]-b[m][k])<1e-10,(case,name,label,m)
        if case in ('flicker','colour_stress'):
            assert res['hash']['candidate']==hashlib.sha256((D/'candidates.py').read_bytes()).hexdigest()
            for scene in (('hold','integer') if case=='flicker' else ('hold','integer_xy')):
                assert max(res['mean'][scene]['three']['step'])<1e-10
    assert len(vals['realtex']['coords'])==10
    assert vals['balance_ablation']['conditions']==4
    assert abs(vals['balance_ablation']['mean']['away'][2]-vals['flicker']['mean']['sat']['three']['away'][2])<1e-10
    imgs=vals['images']
    assert len(imgs)==3
    for style in imgs.values():
        assert set(style)==set('0123')
        for z in style.values():
            assert set(z)==set(keys+['hybrid'])
            assert all(v['count']==373248 and v['dark_count']>0 and 0<=v['worse']<=32 for v in z.values())
    clip=load('clamp')
    sparse=load('sensitivity')
    assert set(sparse)==set(imgs)
    for style,groups in imgs.items():
        for j,t in groups.items():
            bound=clip['images'][style][j]['bound15']
            for name in ('dark','color','N3'):
                assert abs(bound[name]-t['guard'][name])<1.e-10
            assert bound['max']<=.1875+1.5*13/27+1.e-10
        for field in ('A','B'):
            assert set(sparse[style][field])==set(keys)-{'V3'}
            for key,c in sparse[style][field].items():
                assert c['all']['center']['n']==50244
                if field=='A' and key in ('guard','plain','fence'):assert c['all']['center']['over1']==0
    assert clip['summary']['bound15']['n']==4478976
    for name,v in clip['estimates'].items():
        if name.endswith('/bound15'):
            assert vals['prediction'][name.replace('/bound15','/guard')]==v
    print('CPU and SPIR-V checks OK')
def gpu():
    stats=report()
    if (D/'evidence/scores.json').exists():assert json.loads(json.dumps(stats))==load('scores')
    vals={tuple(k.split('/')):v for k,v in load('prediction').items()}
    assert check(vals,D.parent/'denge/evidence')<.0001
    for phase,ids in [('texture',('tone',)),('light',r.variants['light']),('stable',r.variants['stable']),('soft',r.variants['soft']),('guard',r.variants['guard'])]:
        check(vals,r.EV,phase,ids)
    a=r.combine()[-1]
    for m,z in a.items():
        for key,d in z.items():
            if key[-1] in r.light:
                # In both dark-rise controls, some history survives through frame 6.
                # Verify the observed split rather than treating a partial reset as a full one.
                tail=[d[f'age{i}'] for i in range(3,7)]
                if key[1:] == ('dark','rise'):
                    assert min(tail)>0.,(key,m,tail)
                else:
                    assert tail==[0.]*4,(key,m,tail)
            if key[-1]=='fall':
                for c in ['first6','away','chroma',*r.AGES]:assert d[c]==z[key[0],key[1],'flash6'][c]
    for name,m in stats['dark'].items():
        assert m['trail']['n']==8 and stats['light'][name]['first6']['n']==24
        assert stats['pan'][name]['temporal']['n']==12 and stats['dark_walk'][name]['away']['n']==4
    if (D/'evidence/compare.json').exists():
        from compare import compare
        assert load('compare')==compare()
    print('Vulkan logs checked',len(a),'methods')
if __name__=='__main__':
    if '--cpu' not in sys.argv:bad_data();gpu()
    if '--gpu' not in sys.argv:cpu()

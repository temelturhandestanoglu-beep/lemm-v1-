"""Check unaltered controls, structure, corrupted captures, and cross-suite reproducibility."""
from pathlib import Path
import sys,hashlib,tempfile,json
from statistics import mean
import numpy as np
import records as r
from results import D,load,report
sys.path.insert(0,str(D.parent/'bagimsiz'))
from directional import combine
sys.path.pop(0)
from candidates import batch
def require_rejection(fn):
    try:fn()
    except (ValueError,AssertionError,KeyError,IndexError):return
    raise AssertionError('invalid record survived')
def corrupt():
    path=r.EV/'first-base.txt'
    source=path.read_text().splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/path.name
        f.write_text(path.read_text())
        r.read('first','base',tmp)
        def bad(data):
            f.write_text('\n'.join(data)+'\n')
            require_rejection(lambda:r.read('first','base',tmp))
        bad(source[:-1]);bad(source+source[-1:])
        for txt,n,x in [('RROW flat walk30 round',4,'1'),('RROW flat walk30 round',10,'1.875'),
                ('AAGE flat walk60 V3',4,'nan'),('AROW tint walk60 round',6,'1'),
                ('AROW flat walk30 low25',8,'11'),('ILOCK 1',3,'1'),('ALOCK 2',5,'1'),
                ('AROW colour rise V3',9,'0.99'),('RROW dark rise low37',4,'inf'),('KROW 0 30 V3',7,'1.35'),
                ('PROW 0.125 V3',5,'1.0'),('IROW V3 spill',6,'1.3'),('ADONE',1,'2879'),('KPART 30 V3',3,'-1'),('KPART 60 round',8,'9999999'),
                ('KPART 45 low25',2,'bogus'),('KPART 90 low62',4,'999999')]:
            lines=source[:]
            i=next(j for j,v in enumerate(lines) if v.startswith(txt+' '))
            p=lines[i].split();assert p[n]!=x;p[n]=x;lines[i]=' '.join(p)
            bad(lines)
        phase='second'
        f=Path(tmp)/'second-base.txt'
        lines=(r.EV/f.name).read_text().splitlines()
        for prefix,index,x in [('JPART 30 V3',3,'-1'),('JROW 0 45 round',11,'nan'),('JDONE',1,'479')]:
            data=lines[:]
            i=next(j for j,v in enumerate(lines) if v.startswith(prefix+' '))
            z=data[i].split();assert z[index]!=x;z[index]=x;data[i]=' '.join(z)
            f.write_text('\n'.join(data)+'\n')
            require_rejection(lambda:r.read(phase,'base',tmp))
    print('Rejected 22 negative controls')
names=list(dict.fromkeys(['V3',*(v for z in r.variants.values() for v in z)]))
def previous(s):
    return json.loads((D.parent/'ayrim/evidence'/(s+'.json')).read_text())
def extensions():
    import component
    tab=load('component')
    assert tab['sweep']==component.sweep()
    assert len(tab['groups'])==12
    rails=load('rails')
    for f,h in rails['hash'].items():
        assert f in ('rails.py','component.py','candidates.py') and hashlib.sha256((D/f).read_bytes()).hexdigest()==h
    assert len(rails['cases'])==rails['sweeps']==37 and rails['levels']==256
    assert sum(rails['summary'][key]['guarded']['new_both'] for key in ('steady6','steady24'))==12
    assert rails['summary']['grey']['channel']['backsteps']==1
    assert rails['summary']['grey']['shoulder']['backsteps']==0
    expected=['V3','guarded','channel','aligned','shoulder']
    for label,row in tab['groups'].items():
        style,i=label.split('/')
        assert list(row)==expected
        for m in ['V3','guarded']:
            for key in ('N3','dark','color','horizontal','worse'):
                assert abs(row[m][key]-load('still')[style][i][m][key])<1.e-9
    for label in ('exposure','transitions'):
        a,b=load(label),load('channel_'+label)
        assert b['names']==expected and b['counts']==a['counts']
        assert b['hash']['candidate']==rails['hash']['component.py']
        cases=list(b['cases'].values()) if label=='exposure' else [q for v in b['cases'].values() for q in v.values()]
        assert b['mean']==combine(cases)
        if label=='exposure':
            from exposure import stats
            assert b['worse']==stats(type('Metric',(),{'combine':staticmethod(combine)}),cases)['worse']
        def check_means(v,w):
            if isinstance(v,dict):
                assert set(v)==set(w)
                for k in v:check_means(v[k],w[k])
            elif isinstance(v[0],list):
                for i,j in zip(v,w,strict=True):check_means(i,j)
            else:
                for m in ('V3','guarded'):assert abs(v[a['names'].index(m)]-w[expected.index(m)])<1.e-9
        check_means(a['mean'],b['mean'])
        json.dumps(b,allow_nan=False)
    print('Component experiments and original V3/Guarded controls match.')
def cpu():
    extensions()
    d=load('directional')
    assert d['names']==names
    for data in ['directional','boundary','still','cost','flicker','noise','colour_stress','realtex','continuous']:
        json.dumps(load(data),allow_nan=False)
    assert d['hash']['candidate']==hashlib.sha256((D/'candidates.py').read_bytes()).hexdigest()
    pairs=[v for group in d['cases'].values()for v in group.values()]
    assert d['counts']['pairs']==len(pairs)==56 and d['mean']==combine(pairs)
    assert d['counts']['impulses_per_type']==416
    assert d['impulses']==combine(list(d['impulse_cases'].values()))
    assert all(len(v)==7 for v in d['cases'].values())
    for label,states in d['by_color'].items():assert states==combine([v[label]for v in d['cases'].values()])
    q=load('boundary')
    assert set(q)=={'X','A','uniform','both'}
    for vals in q.values():
        assert set(vals)==set(names[1:])
        assert all(t['n']==41472 and 0<=t['above1']<=t['tint']<=t['n'] for t in vals.values())
    assert all(v[m]['peak8']==0 and v[m]['tint']==0 for v in q.values() for m in names[1:])
    old=previous('directional')
    for mode in ('raw','rounded'):
        for col in ('old','overshoot','rms','away','color'):
            for m in ['V3','round']:
                assert abs(d['mean'][mode][col][names.index(m)]-old['mean'][mode][col][old['names'].index(m)])<1e-10
    e=load('extra')
    assert names==e['names'] and len(e['by_color'])==12
    assert not set(map(tuple,e['deltas'].values()))&set(map(tuple,d['deltas'].values()))
    assert all(len(v)==18 and v[0]==0 and max(v)<=96 for v in e['worse'].values())
    z=load('transitions')
    assert z['counts']['pairs']==36 and z['counts']['steps']==960 and z['names']==names
    assert z['mean']==combine([v for group in z['cases'].values() for v in group.values()])
    assert z['hash']['candidate']==d['hash']['candidate']
    w=load('spectrum')
    assert w['names']==names and w['n']==160
    cases=[v for group in w['samples'].values()for v in group.values()]
    assert len(cases)==160 and w['mean']==combine(cases)
    for mode,data in w['worse'].items():
        for col,arr in data.items():
            assert arr==[sum(v[mode][col][j]>v[mode][col][0]+1.e-10 for v in cases)for j in range(18)]
    import extremes
    assert load('extremes')==extremes.run()
    phase=load('phase')
    assert set(phase)=={'wide','fine','base','alt'}
    assert phase['wide']['unguarded']['changed']==2607
    for v in phase.values():
        assert set(v)==set(names[1:]+['unguarded'])
        for m in names[1:]:assert v[m]['changed']==v[m]['peak']==0
    a=load('exposure')
    assert a['names']==names and a['n']==96 and a['counts']['steps']==768
    assert a['hash']['candidate']==d['hash']['candidate']
    assert a['hash']['script']==hashlib.sha256((D/'exposure.py').read_bytes()).hexdigest()
    from exposure import stats
    assert len(a['cases'])==96
    def aggregate(x,rows):
        assert stats(type('Combine',(),{'combine':staticmethod(combine)}),rows)=={k:x[k] for k in ('mean','n','worse')}
    aggregate(a,list(a['cases'].values()))
    for index,key,n in [(0,'by_surface',3),(1,'by_light',4)]:
        assert len(a[key])==n
        for tag,v in a[key].items():
            assert v['n']==96//n
            aggregate(v,[z for t,z in a['cases'].items() if t.split('/')[index]==tag])
    for lab in [w,z,e,a,phase]:json.dumps(lab,allow_nan=False)
    still=load('still')
    assert len(still)==3
    for style,groups in still.items():
        assert len(groups)==4
        for phase,t in groups.items():
            assert set(t)==set(names+['second'])
            assert all(v['count']==373248 and v['dark_count']>0 and v['worse']<=32 for v in t.values())
            for key in ('N3','N1','color','dark','horizontal','edge'):
                assert abs(t['V3'][key]-previous('still')[style][phase]['V3'][key])<1.e-10
            assert t['round']==previous('still')[style][phase]['round']
            for m in names[1:]:
                if t[m]['clip8']>0:print('Additional clipping',style,phase,m,t[m]['clip8'])
    for label,n in [('flicker',1584),('noise',1440),('colour_stress',1824),('realtex',6720)]:
        a,b=load(label),previous(label)
        assert a['names']==names and a['counts']['steps']==n
        if label=='realtex':assert a['coords']==b['coords'] and a['inputs']==b['inputs']
        for k,z in a['mean'].items():
            u=b['mean'][k]
            if label in ('flicker','colour_stress'):
                v=next(iter(z));z,u=z[v],u[v]
            for col in ('level','away','rounded_away','step','last'):
                for m in ('V3','round'):
                    assert abs(z[col][names.index(m)]-u[col][b['names'].index(m)])<1.e-10,(label,k,col,m)
            if k in ('hold','integer','integer_xy','neutral','static_rgb'):assert max(z['step'])<1e-9
    c=load('continuous')
    assert c['length']==4096 and c['methods']==names and len(c['results'])==4
    for v in c['results'].values():assert sum(z['n'] for k,z in v.items() if not k.endswith(('_halo','_affected')))==4093
    for met,vals in c['mean'].items():
        assert abs(vals[0]-previous('continuous')['mean'][met][0])<1e-10
        for i,z in enumerate(vals):assert abs(z-mean(v[met]['rms'][i] for v in c['results'].values()))<1.e-10
    cost=load('cost')
    assert set(cost)==set(m.lower() for m in names)
    for variant,stats in cost.items():
        for mode in ('base','perf'):
            for key in ('image_reads','image_writes','barriers'):assert stats[mode][key]==cost['v3'][mode][key]
        if variant!='v3':
            assert stats['clean_checked'] and stats['fault_checked']
            for build in ('clean','fault'):
                path=D/'static'/(variant+'_'+build)/'shadercheck.json'
                if path.exists():
                    proof=json.loads(path.read_text())
                    assert not proof['failures']
                    if build=='clean':assert stats['source']==proof['sources']['candidate']['input_sha']
    assert cost['round']['source']==previous('cost')['round']['source']
    print('CPU, previous controls and compiled shader records consistent.')
def vulkan():
    corrupt()
    part=r.breakdown()
    assert len(part)==144
    h,split=r.hue()
    assert len(h)==15 and len(split)==120 and all(len(v)==8 for v in h.values())
    assert set(h)==set(names)-{'low25','low37','low62'}
    for k,v in split.items():
        assert all(v[f]==part[k][f] for f in ('inner_n','edge_n'))
    for k,v in part.items():
        assert abs(v['edge_weight']- {30:.0675,45:.1032,60:.1376,90:.2064}[k[1]])<.0002
    a=r.combine()[-1]
    assert list(a)==names
    for m,rows in a.items():
        for k,d in rows.items():
            if k[-1]=='fall':
                for c in ['first6','away','chroma',*r.AGES]:assert d[c]==rows[k[0],k[1],'flash6'][c],(m,k,c)
            if k[-1] in r.light and k[1:]!=('dark','rise'):
                if m=='V3':assert max(d[age] for age in r.AGES[2:])==0.
                if any(d[age] for age in r.AGES[2:]):
                    print('Nonzero light residual beyond frame 2',m,k,[d[age] for age in r.AGES[2:]])
    z=report()
    for m in names:
        assert z['light'][m]['first6']['n']==24 and z['light18'][m]['first6']['n']==18
        assert z['dark'][m]['trail']['n']==8 and z['pan'][m]['temporal']['n']==12
    if (r.EV/'scores.json').exists():assert load('scores')==json.loads(json.dumps(z))
    print('Vulkan measurements passed structural checks')
if __name__=='__main__':
    if '--cpu' not in sys.argv:vulkan()
    if '--gpu' not in sys.argv:cpu()
